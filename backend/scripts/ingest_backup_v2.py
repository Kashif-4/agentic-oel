import os
import fitz  # PyMuPDF
from dotenv import load_dotenv
import google.generativeai as genai
from PIL import Image, ImageDraw, ImageFont
import io
import json
import time
from vector_store import VectorStore

# Fix for "Decompression Bomb" error if images are large
Image.MAX_IMAGE_PIXELS = None

# Setup — always load .env from backend dir, regardless of cwd
_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
_BACKEND_DIR = os.path.dirname(_SCRIPT_DIR)
load_dotenv(dotenv_path=os.path.join(_BACKEND_DIR, '.env'))

# Configure Gemini - expecting GEMINI_API_KEY in .env
api_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_GENERATIVE_AI_API_KEY")
if api_key:
    genai.configure(api_key=api_key)

# Directories
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
BACKEND_DIR = os.path.dirname(BASE_DIR)
DATA_DIR = os.path.join(BACKEND_DIR, "data")
PROCESSED_DIR = os.path.join(BACKEND_DIR, "processed")
DEBUG_DIR = os.path.join(BACKEND_DIR, "debug_output")

os.makedirs(DEBUG_DIR, exist_ok=True)
os.makedirs(PROCESSED_DIR, exist_ok=True)

import re

class IngestionPipeline:
    # 3 verified VLM models — each has its own 20 RPD quota (= 60 total)
    VLM_MODELS = [
        "gemini-2.5-flash-lite",        # Fastest, cheapest
        "gemini-2.5-flash",             # More capable
        "gemini-3-flash-preview",       # Newest
    ]

    def __init__(self, pdf_path: str):
        self.pdf_path = pdf_path
        if not os.path.exists(pdf_path):
            raise FileNotFoundError(f"PDF not found at {pdf_path}")
        
        self.filename = os.path.basename(pdf_path)
        self.paper_metadata = self.parse_metadata_from_filename(self.filename)
        self.paper_id = self.paper_metadata.get("id")
        
        self.doc = fitz.open(pdf_path)
        
        # Multi-model rotation: start with the first model
        self.current_model_idx = 0
        self.model = genai.GenerativeModel(self.VLM_MODELS[self.current_model_idx])
        print(f"Starting with VLM: {self.VLM_MODELS[self.current_model_idx]}")
        
        self.vector_store = VectorStore()
        
        # State Tracking for Multi-page Questions
        self.current_question_num = 0
        self.global_sequence = 0

    def rotate_model(self):
        """Switch to the next VLM model when rate-limited."""
        self.current_model_idx = (self.current_model_idx + 1) % len(self.VLM_MODELS)
        model_name = self.VLM_MODELS[self.current_model_idx]
        self.model = genai.GenerativeModel(model_name)
        print(f"   >> Rotated to VLM: {model_name}")
        return model_name

    def parse_metadata_from_filename(self, filename: str):
        """
        Parses filenames like '0625_s25_qp_41.pdf' or '9702_w21_qp_12.pdf'.
        Returns a dict with subject, year, season, paper, variant.
        """
        # Clean extension
        name = filename.replace(".pdf", "")
        
        # Regex for standard format: {Subject}_{Season}{Year}_qp_{Paper}{Variant}
        # Matches: 0625_s25_qp_41, 9709_w21_qp_12, etc.
        # Also handles cases without 'qp' if distinct: 0625_s25_41
        
        data = {
            "id": name,
            "subject_code": "0000",
            "year": 2000,
            "season": "u", # unknown
            "paper_number": 0,
            "variant": 0
        }
        
        try:
            parts = name.split('_')
            
            # 1. Subject (First part)
            data["subject_code"] = parts[0]
            
            # 2. Year & Season (Second part: s25, w21, m22)
            if len(parts) > 1:
                season_yr = parts[1]
                data["season"] = season_yr[0]
                data["year"] = 2000 + int(season_yr[1:])
            
            # 3. Paper & Variant (Last part usually, ignore 'qp')
            # Look for the last numeric/alphanumeric part that isn't the subject or season
            valid_parts = [p for p in parts if p not in ['qp', 'question', 'paper', data["subject_code"], parts[1]]]
            if valid_parts:
                pv = valid_parts[-1] # e.g. "41"
                if len(pv) >= 2 and pv.isdigit():
                    data["paper_number"] = int(pv[0])
                    data["variant"] = int(pv[1])
                elif len(pv) == 1 and pv.isdigit():
                    data["paper_number"] = int(pv)
                    
            return data
        except Exception as e:
            print(f"Metadata Parse Error for {filename}: {e}")
            return data

    def run(self):
        print(f"Starting Visual RAG ingestion for {self.paper_id}")
        start_time = time.time()
        
        # Ensure paper exists in DB
        self.ensure_paper_exists()
        
        for page_num in range(len(self.doc)):
            self.process_page(page_num)
            time.sleep(5) # Rate limiting buffer
            
        print(f"Ingestion complete in {time.time() - start_time:.2f}s")

    def ensure_paper_exists(self):
        """Insert paper metadata into DB."""
        if not self.vector_store.supabase: return
        
        paper_data = {
            "id": self.paper_id,
            "subject_code": self.paper_metadata["subject_code"],
            "year": self.paper_metadata["year"],
            "season": self.paper_metadata["season"],
            "paper_number": self.paper_metadata["paper_number"],
            "variant": self.paper_metadata["variant"]
        }
        
        try:
            self.vector_store.supabase.table("papers").insert(paper_data).execute()
            print(f"Paper record verified: {self.paper_id} ({paper_data['year']} {paper_data['season']})")
        except Exception as e:
            # Likely duplicate key, ignore
            pass

    def process_page(self, page_num: int):
        print(f"[{self.paper_id}] Analysing Page {page_num + 1}/{len(self.doc)}...")
        page = self.doc.load_page(page_num)
        
        # Render Image (1.5x zoom - enough for legibility, saves tokens)
        pix = page.get_pixmap(matrix=fitz.Matrix(1.5, 1.5))
        
        # Check for Instruction Page (mostly text, specific keywords)
        text = page.get_text("text")
        if page_num == 0 and ("INSTRUCTIONS" in text or "UCLES" in text or "Cambridge" in text):
            print(f"Skipping Page {page_num + 1} (Instructions Page)")
            return
        # Check for BLANK PAGE
        if "BLANK PAGE" in text.upper() and len(text.strip()) < 80:
            print(f"Skipping Page {page_num + 1} (Blank Page)")
            return
        img_data = pix.tobytes("png")
        image = Image.open(io.BytesIO(img_data))
        
        # Call Gemini (Hierarchical Visual Analysis)
        elements = self.analyze_page_with_gemini(image, page_num + 1)
        
        if not elements:
            print(f"No elements found on page {page_num+1}.")
            return

        # Process Elements
        width, height = image.size
        
        for el in elements:
            self.global_sequence += 1
            
            # Update State: Question Number
            q_num = el.get("question_number")
            if q_num:
                self.current_question_num = q_num
            else:
                q_num = self.current_question_num
            
            # --- NOISE FILTER (BEFORE cropping to avoid wasted images) ---
            hierarchical_part = el.get("part", "") # e.g. "b(ii)"
            raw_text = el.get("text_content", "")
            el_type = el.get("type", "text")
            
            clean_desc = raw_text.strip()
            # Skip noise: answer lines, marks-only, very short text
            if len(clean_desc) < 20 and not el.get('description'):
                # Check if it's just dots, marks like [4], or answer templates
                import re as _re
                if _re.match(r'^[\[\]\d\s\.=,]+$', clean_desc) or len(clean_desc) < 10:
                    print(f"   ~ Noise skip Q{q_num} {hierarchical_part}: '{clean_desc}'")
                    continue
            
            # --- VISUAL EXTRACTION ---
            clean_box = el.get("box_2d", [0, 0, 0, 0])
            image_url = "" 
            
            # Validate box
            if not all(c == 0 for c in clean_box) and len(clean_box) == 4:
                ymin, xmin, ymax, xmax = clean_box
                # FULL-WIDTH crop: use fixed left/right margins (exam content area)
                LEFT_MARGIN = 0.03   # 3% from left edge
                RIGHT_MARGIN = 0.97  # 3% from right edge
                crop_area = (LEFT_MARGIN * width, ymin * height, RIGHT_MARGIN * width, ymax * height)
                
                try:
                    cropped_img = image.crop(crop_area)
                    filename = f"{self.paper_id}_q{q_num}_seq{self.global_sequence}.png"
                    local_path = os.path.join(PROCESSED_DIR, filename)
                    cropped_img.save(local_path)
                    image_url = self.vector_store.upload_image(local_path)
                except Exception as e:
                    print(f"Cropping/Upload failed: {e}")
            else:
                 print(f"Warning: Invalid box for Q{q_num}, skipping image.")

            # Prepare DB Payload
            description = f"{el_type.upper()} {hierarchical_part}: {raw_text}"
            if el_type == "diagram":
                description += f"\nVisuals: {el.get('description', '')}"
            if el_type == "mcq":
                 description += f"\nOptions: {el.get('description', '')}"

            # 2. Generate Embedding (text-embedding-004 via gemini-embedding-001, 768 dims)
            embedding = None
            try:
                embedding = self.vector_store.embed_text(description)
                time.sleep(2)  # be polite to the quota
            except Exception as e:
                print(f"   ! Embedding failed: {e}. Skipping embed for this item.")
            
            # 3. Insert (only if embedding succeeded, to avoid garbage data)
            if embedding is None:
                print(f"   - Skipping Q{q_num} {hierarchical_part} (no embedding)")
                continue

            q_data = {
                "paper_id": self.paper_id,
                "question_number": q_num,
                "part": hierarchical_part,
                "image_path": image_url or "",
                "content_description": description,
                "embedding": embedding,
                "sequence_order": self.global_sequence,
                "is_diagram": (el_type == "diagram")
            }
            if self.vector_store.supabase:
                try:
                    self.vector_store.supabase.table("questions").insert(q_data).execute()
                    print(f"   -> Saved Q{q_num} {hierarchical_part}")
                except Exception as e:
                    print(f"Error saving question: {e}")
            else:
                self.vector_store.add_question(q_data)

    def analyze_page_with_gemini(self, image, page_num):
        prompt = f"""
        Analyze this exam page. Break it down into LOGICAL QUESTION PARTS.
        
        Current Question Number from previous page: {self.current_question_num}.
        
        Return a JSON List of objects:
        {{
            "question_number": int (null if continuation, or if it's just instructions),
            "part": str (e.g. "a", "b", "c(i)"),
            "type": "question_block" | "diagram" | "mcq",
            "text_content": "The exact text visible in this block...",
            "description": "Visual details for diagrams OR list of options for MCQs",
            "box_2d": [ymin, xmin, ymax, xmax] (0-1000 scale)
        }}
        
        RULES:
        1. **LOWEST ANSWERABLE UNIT**:
           - Create a SEPARATE box for every sub-part that has its own answering space or marks (e.g. "(a)", "(b)", "(i)", "(ii)").
           - If "(a)" has sub-parts "(i)" and "(ii)", keep "(i)" and "(ii)" SEPARATE from each other.
           
        2. **GROUPING CONTEXT (CRITICAL)**:
           - **NEVER create a standalone "diagram" type.** Diagrams MUST ALWAYS be grouped into the same bounding box as the question text that references them.
           - If a question part says "Fig. 4.1 shows..." then the bounding box for that part MUST include BOTH the text AND Fig. 4.1.
           - If a main part (e.g. "2(a)") has introductory text/diagram followed by sub-parts "(i)" and "(ii)":
             - Include the introductory text AND diagram in the box for the **FIRST** sub-part ("(i)").
             - Do NOT create a separate box just for the diagram. It MUST be part of an answerable unit.
             
        3. **MULTI-PAGE QUESTIONS**:
           - If a question starts on the previous page and matches the `Current Question Number`, output `question_number: null` (or the number) and the correct `part` (e.g. "c").
           - Look for "Question X continued" or just the next part label.
           
        4. **IGNORE NOISE (CRITICAL)**:
           - **IGNORE THE ENTRIE FIRST PAGE** if it contains only Instructions/Title (e.g. "READ THESE INSTRUCTIONS", "Cambridge Assessment").
           - IGNORE page headers like "UCLES 2025" or "0625/41/M/J/25".
           - IGNORE "DO NOT WRITE IN THIS MARGIN".
           - IGNORE "Turn over".
           - IGNORE Barcodes.
           - IGNORE "BLANK PAGE".
           - ONLY return actual exam Content.
           
        5. **MCQs**: Capture the Question + ALL Options (A,B,C,D) as ONE block.
        
        6. **Coordinates**: precision 0-1000.
        
        7. **INCLUDE EVERYTHING IN ONE BOX PER PART (CRITICAL)**:
           - Each answerable part gets ONE bounding box that spans from the question text all the way DOWN to include:
             * The dotted answer lines below it (..................)
             * The marks indicator at the end (e.g. [3], [4], [1])
             * Any answer template like "speed = .............. [1]"
           - **NEVER** create a separate box for just dotted lines, just marks, or just an answer template.
           - Example: If (b)(ii) says "State the speed" followed by "speed = ............ [1]", 
             the box for b(ii) MUST include BOTH the question text AND the "speed = ..." line AND the [1].
           - The bounding box should cover the FULL vertical extent from the part label to the last line before the next part.
        """
        
        max_retries = 5
        for attempt in range(max_retries):
            try:
                response = self.model.generate_content([prompt, image])
                text = response.text
                
                # Guard: empty response → retry with different model
                if not text or not text.strip():
                    print(f"   Empty response from VLM on Page {page_num}, rotating model...")
                    self.rotate_model()
                    time.sleep(5)
                    continue
                
                # Sanitize JSON
                if "```json" in text:
                    text = text.split("```json")[1].split("```")[0]
                elif "```" in text:
                    text = text.split("```")[1].split("```")[0]
                
                data = json.loads(text)
                
                # Normalize coordinates to 0-1 AND Add Padding
                for item in data:
                    b = item.get('box_2d', [0,0,0,0])
                    # If Gemini returns 0-1000 (standard), divide by 1000
                    # Add 2% padding (20 units on 1000 scale) to prevent cutoff
                    if any(c > 1.5 for c in b):
                        ymin, xmin, ymax, xmax = b
                        item['box_2d'] = [
                            max(0, ymin - 20) / 1000.0,
                            max(0, xmin - 20) / 1000.0,
                            min(1000, ymax + 20) / 1000.0,
                            min(1000, xmax + 20) / 1000.0
                        ]
                    else:
                        # 0-1 scale case (rare but possible)
                         ymin, xmin, ymax, xmax = b
                         item['box_2d'] = [
                            max(0, ymin - 0.02),
                            max(0, xmin - 0.02),
                            min(1.0, ymax + 0.02),
                            min(1.0, xmax + 0.02)
                        ]
                
                return data
                
            except Exception as e:
                error_str = str(e)
                if "429" in error_str or "quota" in error_str.lower():
                    # Rotate to next model first (instant, no wait)
                    self.rotate_model()
                    # Then wait, increasing each attempt
                    wait_time = 15 * (attempt + 1)  # 15s, 30s, 45s, 60s, 75s
                    print(f"Rate Limit Hit (Page {page_num}). Switched model. Waiting {wait_time}s... ({attempt+1}/{max_retries})")
                    time.sleep(wait_time)
                else:
                    print(f"Gemini Analysis Failed on Page {page_num}: {e}")
                    return []
        
        print(f"Failed to process Page {page_num} after {max_retries} attempts.")
        return []

if __name__ == "__main__":
    import sys
    
    # Check for CLI argument
    if len(sys.argv) > 1:
        target_filename = sys.argv[1]
        print(f"Targeting specific file: {target_filename}")
        full_path = os.path.join(DATA_DIR, target_filename)
        
        if os.path.exists(full_path):
            try:
                pipeline = IngestionPipeline(full_path)
                pipeline.run()
            except Exception as e:
                print(f"Failed to process {target_filename}: {e}")
        else:
            print(f"Error: File {target_filename} not found in {DATA_DIR}")
            
    elif os.path.exists(DATA_DIR):
        pdf_files = [f for f in os.listdir(DATA_DIR) if f.endswith(".pdf")]
        # Filter for likely exam papers
        target_files = [f for f in pdf_files if "qp" in f or "question" in f.lower() or "0625" in f]
        
        if not target_files:
            print("No Question Papers found in backend/data/.")
        else:
            print(f"\nFound {len(target_files)} Papers:")
            for i, f in enumerate(target_files):
                print(f"{i+1}. {f}")
            
            # Interactive Selection
            try:
                choice = input("\nEnter number to ingest (or 'q' to quit): ")
                if choice.lower() == 'q':
                    print("Exiting.")
                    sys.exit(0)
                    
                idx = int(choice) - 1
                if 0 <= idx < len(target_files):
                    target_file = target_files[idx]
                    full_path = os.path.join(DATA_DIR, target_file)
                    
                    try:
                        pipeline = IngestionPipeline(full_path)
                        pipeline.run()
                    except Exception as e:
                        print(f"Failed to process {target_file}: {e}")
                else:
                    print("Invalid selection.")
            except ValueError:
                print("Invalid input.")
    else:
        print("backend/data dir missing")
