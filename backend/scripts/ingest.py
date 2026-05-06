import os
import fitz  # PyMuPDF
import sys
if sys.platform == "win32":
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

from dotenv import load_dotenv
# from google.generativeai import ... # REMOVED DUE TO HANGS
from PIL import Image, ImageDraw, ImageFont
import io
import json
import time
import base64
from vector_store import VectorStore

try:
    from groq import Groq
    GROQ_AVAILABLE = True
except ImportError:
    GROQ_AVAILABLE = False
    print("⚠️  groq package not installed — run: pip install groq")

from PIL import Image, ImageDraw, ImageFont
import io
import json
import time
import base64

# Fix for "Decompression Bomb" error if images are large
Image.MAX_IMAGE_PIXELS = None

# Setup — always load .env from backend dir, regardless of cwd
_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
_BACKEND_DIR = os.path.dirname(_SCRIPT_DIR)
sys.path.append(_BACKEND_DIR)

from vector_store import VectorStore
load_dotenv(dotenv_path=os.path.join(_BACKEND_DIR, '.env'))

# Configure Gemini
# api_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_GENERATIVE_AI_API_KEY")
# if api_key:
#    genai.configure(api_key=api_key)

# Configure Groq
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
groq_client = Groq(api_key=GROQ_API_KEY) if (GROQ_AVAILABLE and GROQ_API_KEY) else None
if groq_client:
    print("[Groq] Client ready (LLaMA 4 Scout)")
else:
    print("[Groq] Not configured — add GROQ_API_KEY to .env for extra quota")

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
    # Provider pool — format: (provider, model_name)
    # Gemini: 20 req/day per model (free). Groq: 14,400 req/day (free).
    VLM_POOL = [
        ("groq",   "llama-3.2-11b-vision-preview"),
        ("groq",   "llama-3.2-90b-vision-preview"),
        ("gemini", "gemini-2.0-flash"),                   
        ("gemini", "gemini-flash-latest"),               
    ]

    def __init__(self, pdf_path: str):
        self.pdf_path = pdf_path
        if not os.path.exists(pdf_path):
            raise FileNotFoundError(f"PDF not found at {pdf_path}")
        
        self.filename = os.path.basename(pdf_path)
        self.paper_metadata = self.parse_metadata_from_filename(self.filename)
        self.paper_id = self.paper_metadata.get("id")
        
        self.doc = fitz.open(pdf_path)

        # Filter pool to available providers
        self.active_pool = [
            (p, m) for p, m in self.VLM_POOL
            if p == "gemini" or (p == "groq" and groq_client is not None)
        ]
        if not self.active_pool:
            raise RuntimeError("No VLM providers available — check API keys")
        
        self.current_model_idx = 0
        self._set_model(self.current_model_idx)
        
        self.vector_store = VectorStore()
        self.current_question_num = 0
        self.global_sequence = 0

    def _set_model(self, idx: int):
        provider, model_name = self.active_pool[idx]
        self.model = None 
        self.current_provider = provider
        self.current_model_name = model_name
        print(f"   >> Active VLM: [{provider.upper()}] {model_name}")

    def rotate_model(self):
        """Switch to the next VLM in the pool when rate-limited."""
        self.current_model_idx = (self.current_model_idx + 1) % len(self.active_pool)
        self._set_model(self.current_model_idx)
        return self.current_model_name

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
        
        # VLM: Get question boundaries + content (ONE entry per question)
        questions = self.analyze_page_with_gemini(image, page_num + 1)
        
        if not questions:
            print(f"No questions found on page {page_num+1}.")
            return

        width, height = image.size
        LEFT_MARGIN = 0.05   # Skip corner marks on left
        RIGHT_MARGIN = 0.95  # Skip corner marks on right
        
        for q in questions:
            self.global_sequence += 1
            
            # Resolve question number
            q_num = q.get("question_number") or self.current_question_num
            
            # --- LOGICAL JUMP GUARD ---
            # If Q jumps significantly (e.g. +3 or more) and it's a continuation page,
            # or it matches a suspiciously high number like 9 when we were at 4, 
            # it's likely a Figure hallucination.
            if self.current_question_num > 0 and q_num > self.current_question_num + 2:
                # Check if the content looks like a continuation (no bold Q start)
                if not re.match(r'^\d+\s', content): 
                    print(f"   ⚠️ Guard: Q{q_num} looks like hallucinated Fig. Reverting to Q{self.current_question_num}")
                    q_num = self.current_question_num
            
            self.current_question_num = q_num
            
            content = q.get("content", "")
            topics = q.get("topics", [])
            marks = q.get("marks", 0)
            y_start = q.get("y_start", 0) / 1000.0
            y_end = q.get("y_end", 1000) / 1000.0
            
            # --- CROP ONE IMAGE for the whole question ---
            # Trust VLM coordinates — just add tiny padding for visual comfort
            y_start = max(0, y_start - 0.005)
            y_end = min(1, y_end + 0.005)
            
            crop_area = (
                LEFT_MARGIN * width,
                y_start * height,
                RIGHT_MARGIN * width,
                y_end * height
            )
            
            image_url = ""
            try:
                cropped_img = image.crop(crop_area)
                filename = f"{self.paper_id}_q{q_num}_p{page_num+1}.png"
                local_path = os.path.join(PROCESSED_DIR, filename)
                cropped_img.save(local_path)
                image_url = self.vector_store.upload_image(local_path)
                print(f"   [Photo] Q{q_num} (page {page_num+1}) -> 1 image")
            except Exception as e:
                print(f"   Cropping failed for Q{q_num}: {e}")
            
            # --- ONE EMBEDDING from content + topics ---
            description = f"Question {q_num}: {content}"
            if topics:
                description += f"\nTopics: {', '.join(topics)}"
            if marks:
                description += f"\nMarks: {marks}"
            
            embedding = None
            try:
                embedding = self.vector_store.embed_text(description)
                time.sleep(2)  # Rate limit buffer
            except Exception as e:
                print(f"   [Error] Embedding failed: {e}")
            
            if embedding is None:
                print(f"   - Skipping Q{q_num} (no embedding)")
                continue
            
            # --- ONE DB ROW per question per page ---
            q_data = {
                "paper_id": self.paper_id,
                "question_number": q_num,
                "part": "full",
                "image_path": image_url or "",
                "content_description": description,
                "embedding": embedding,
                "sequence_order": self.global_sequence,
                "is_diagram": False,
                "marks": int(marks) if marks else 0,
                "topic_tags": topics
            }
            if self.vector_store.supabase:
                try:
                    self.vector_store.supabase.table("questions").insert(q_data).execute()
                    print(f"   [OK] Saved Q{q_num} ({len(content)} chars, {len(topics)} topics)")
                except Exception as e:
                    print(f"Error saving question: {e}")
            else:
                self.vector_store.add_question(q_data)

    def _call_groq_vlm(self, image: Image.Image, prompt: str) -> str:
        """Call Groq's vision API with a PIL image."""
        buffer = io.BytesIO()
        image.save(buffer, format="PNG")
        b64 = base64.b64encode(buffer.getvalue()).decode("utf-8")
        response = groq_client.chat.completions.create(
            model=self.current_model_name,
            messages=[{
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{b64}"}}
                ]
            }],
            max_tokens=4096,
        )
        return response.choices[0].message.content

    def analyze_page_with_gemini(self, image, page_num):
        # Define the exact 16 physics topics we use in the dashboard
        PHYSICS_TOPICS = [
            "Kinematics", "Dynamics", "Mass, Weight & Density", "Turning Effects of Forces",
            "Deformation", "Momentum", "Energy, Work & Power", "Pressure", "Thermal Physics",
            "Waves", "Light & Sound", "Electricity & DC Circuits", "Magnetism & Electromagnetism",
            "Nuclear Physics", "Space Physics", "General / Uncategorized"
        ]
        
        prompt = f"""Analyze this exam paper page. Return a JSON list with ONE entry per QUESTION (not per sub-part).

Previous page ended with Question: {self.current_question_num}

For each question, return:
{{
    "question_number": int (use {self.current_question_num} if it continues from previous page),
    "y_start": int (top of question, 0-1000 scale),
    "y_end": int (bottom of question including answer lines and marks, 0-1000 scale),
    "content": "Complete text of the question parts, answer templates, and visual descriptions. Describe diagrams but NEVER use Fig numbers as the question_number.",
    "topics": ["topic1", "topic2"], // MUST CHOOSE EXCLUSIVELY FROM THE APPROVED LIST BELOW
    "marks": int // total marks for this entire question (sum of sub-parts)
}}

APPROVED TOPIC LIST:
{json.dumps(PHYSICS_TOPICS)}

RULES:
1. **NO HALLUCINATIONS**: If a question continues, use {self.current_question_num}. NEVER use Figure numbers (like "Fig. 9") as the question_number.
2. **STRICT TOPICS**: The 'topics' array MUST ONLY contain strings exactly matching the APPROVED TOPIC LIST. Pick 1 to 3 relevant topics. If none fit perfectly, use "General / Uncategorized". DO NOT INVENT TOPICS.
3. y_start = where the question content starts. NEVER include barcodes or headers.
4. CONTENT SINGLE LINE: The 'content' field MUST be a single string with NO literal newlines.
5. IGNORE: barcodes, UCLES headers, corner marks, 'Turn over', blank pages.
"""
        
        max_retries = 5
        for attempt in range(max_retries):
            try:
                # Dispatch to correct provider
                if True: # Force Groq for now to avoid Gemini hang
                    text = self._call_groq_vlm(image, prompt)
                else:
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
                
                # Fix common JSON issues: unescaped newlines inside strings
                text = text.strip()
                
                try:
                    data = json.loads(text)
                except json.JSONDecodeError as je:
                    print(f"   JSON error on Page {page_num} (attempt {attempt+1}): {je}")
                    
                    # Robust cleaning: extract the content between "content": " and the next marker
                    import re
                    content_match = re.search(r'("content":\s*")(.*?)("(?:\s*,\s*"topics"|\s*}))', text, flags=re.DOTALL)
                    if content_match:
                        prefix, content, suffix = content_match.groups()
                        # Flatten newlines and escape quotes within the actual content string
                        cleaned_content = content.replace('\n', ' ').replace('"', '\\"')
                        fixed_text = text[:content_match.start()] + prefix + cleaned_content + suffix + text[content_match.end():]
                        try:
                            data = json.loads(fixed_text)
                        except:
                            self.rotate_model()
                            time.sleep(5)
                            continue
                    else:
                        # Backup: just try stripping all newlines
                        try:
                            data = json.loads(text.replace('\n', ' '))
                        except:
                            self.rotate_model()
                            time.sleep(5)
                            continue
                
                if not isinstance(data, list):
                    data = [data]
                
                print(f"   [Debug] VLM extracted {len(data)} questions")
                for item in data:
                    print(f"     - Q{item.get('question_number')}: Marks={item.get('marks')}, Topics={item.get('topics')}")
                
                return data
                
            except Exception as e:
                error_str = str(e)
                if "429" in error_str or "quota" in error_str.lower():
                    self.rotate_model()
                    wait_time = 15 * (attempt + 1)
                    print(f"Rate Limit Hit (Page {page_num}). Switched model. Waiting {wait_time}s... ({attempt+1}/{max_retries})")
                    time.sleep(wait_time)
                else:
                    print(f"Gemini Analysis Failed on Page {page_num}: {e}")
                    self.rotate_model()
                    time.sleep(5)
                    continue  # Retry instead of giving up immediately
        
        print(f"Failed to process Page {page_num} after {max_retries} attempts.")
        return []

if __name__ == "__main__":
    import sys
    
    # Check for CLI argument (single file by name)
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
        pdf_files = sorted([f for f in os.listdir(DATA_DIR) if f.endswith(".pdf")])
        target_files = [f for f in pdf_files if "qp" in f or "question" in f.lower()]
        
        if not target_files:
            print("No Question Papers found in backend/data/.")
        else:
            # Query Supabase for already processed papers
            processed_pairs = set()
            try:
                vs = VectorStore()
                if vs.supabase:
                    res = vs.supabase.table("papers").select("id").execute()
                    processed_pairs = {r["id"] for r in res.data}
            except Exception as e:
                print(f"Warning: Could not fetch processed status: {e}")

            print(f"\nFound {len(target_files)} Papers:")
            for i, f in enumerate(target_files):
                paper_id = f.replace(".pdf", "")
                status = "[DONE]" if paper_id in processed_pairs else "[NEW ]"
                print(f"  {i+1}. {status} {f}")
            
            print("\nOptions:")
            print("  • Enter a number       → ingest one paper     (e.g. 2)")
            print("  • Comma-separated nums → ingest multiple      (e.g. 1,3,5)")
            print("  • 'all'                → ingest all papers")
            print("  • 'q'                  → quit")
            
            try:
                choice = input("\nYour choice: ").strip()
                
                if choice.lower() == 'q':
                    print("Exiting.")
                    sys.exit(0)
                elif choice.lower() == 'all':
                    selected = list(range(len(target_files)))
                else:
                    # Parse comma-separated numbers
                    selected = []
                    for part in choice.split(','):
                        idx = int(part.strip()) - 1
                        if 0 <= idx < len(target_files):
                            selected.append(idx)
                        else:
                            print(f"  Skipping invalid number: {part.strip()}")
                
                if not selected:
                    print("No valid papers selected.")
                    sys.exit(0)
                
                print(f"\n{'='*50}")
                print(f"Will ingest {len(selected)} paper(s):")
                for idx in selected:
                    print(f"  • {target_files[idx]}")
                print(f"{'='*50}\n")
                
                for i, idx in enumerate(selected):
                    target_file = target_files[idx]
                    full_path = os.path.join(DATA_DIR, target_file)
                    print(f"\n[{i+1}/{len(selected)}] Starting: {target_file}")
                    print("-" * 50)
                    try:
                        pipeline = IngestionPipeline(full_path)
                        pipeline.run()
                        print(f"✅ Done: {target_file}")
                    except Exception as e:
                        print(f"❌ Failed: {target_file} — {e}")
                    print("-" * 50)
                
                print(f"\n{'='*50}")
                print(f"Batch complete. {len(selected)} paper(s) processed.")
                print(f"{'='*50}")
                    
            except ValueError:
                print("Invalid input — enter numbers only (e.g. '1', '1,3', 'all')")
    else:
        print("backend/data dir missing")

