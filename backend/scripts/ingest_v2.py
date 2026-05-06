import os
import fitz  # PyMuPDF
from dotenv import load_dotenv
import google.generativeai as genai
from PIL import Image
import io
import json
import time
import re
from supabase import create_client
import shutil

# --- Configuration ---
load_dotenv()
api_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_GENERATIVE_AI_API_KEY")
if api_key:
    genai.configure(api_key=api_key)

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")
supabase = create_client(SUPABASE_URL, SUPABASE_KEY)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(os.path.dirname(BASE_DIR), "data")
PROCESSED_DIR = os.path.join(os.path.dirname(BASE_DIR), "processed_v2")

os.makedirs(PROCESSED_DIR, exist_ok=True)

class IngestionV2:
    def __init__(self, pdf_path):
        self.pdf_path = pdf_path
        self.filename = os.path.basename(pdf_path)
        self.doc = fitz.open(pdf_path)
        self.paper_metadata = self.parse_metadata(self.filename)
        
        # Use Flash for fast text extraction from images
        # gemini-flash-latest seems to have better availability/quota than 2.0/2.5 previews
        self.model = genai.GenerativeModel('models/gemini-2.5-flash-lite-preview-09-2025')
        self.embedding_model = 'models/gemini-embedding-001'

    def clear_previous_data(self):
        """
        Clears existing questions, images, and parts for this paper to avoid duplication.
        """
        print(f"Cleaning existing data for {self.paper_metadata['id']}...")
        try:
            # Cascading delete on 'questions' should clear parts and images too
            supabase.table("questions").delete().eq("paper_id", self.paper_metadata['id']).execute()
        except Exception as e:
            print(f"Error cleaning data: {e}")

    def parse_metadata(self, filename):
        # Simplified metadata parsing (Subject_Year_Season_Paper)
        # e.g. 0625_s25_qp_41.pdf
        name = filename.replace(".pdf", "")
        parts = name.split('_')
        
        data = {
            "id": name,
            "subject_code": parts[0] if len(parts) > 0 else "0000",
            "year": 2000,
            "season": "u",
            "paper_number": 0,
            "variant": 0
        }
        
        if len(parts) > 1:
            # Season/Year: s25, w21
            sy = parts[1]
            data["season"] = sy[0]
            data["year"] = 2000 + int(sy[1:])
            
        # Paper/Variant: last part usually
        for p in reversed(parts):
            if p.isdigit() and len(p) == 2:
                data["paper_number"] = int(p[0])
                data["variant"] = int(p[1])
                break
                
        return data

    def ensure_paper_exists(self):
        try:
            supabase.table("papers").insert(self.paper_metadata).execute()
        except:
            pass # Probably exists

    def get_question_boundaries(self):
        """
        Scans PDF for lines starting with standalone numbers (1, 2, 3) 
        and maps them to Page/Y coordinates.
        """
        print(f"Scanning {self.filename} for question boundaries...")
        boundaries = [] # list of {q: 1, page: 1, y: 100}
        
        for pg_idx, page in enumerate(self.doc):
            words = page.get_text("words")
            # Sort by Y then X
            words.sort(key=lambda w: (w[1], w[0]))
            
            for w in words:
                x0, y0, x1, y1, text, block, line, word = w
                
                # Check for Question Number: Left margin (< 60), Digits only
                if x0 < 60 and re.match(r'^\d+$', text):
                    q_num = int(text)
                    
                    # Logic to filter noise (e.g. marks [2], or page numbers)
                    # Page numbers are usually at the very bottom or top-center
                    if y0 > 800 or y0 < 30: 
                        continue
                        
                    # Standard sequence check
                    last_q = boundaries[-1]['q'] if boundaries else 0
                    if q_num == last_q + 1:
                        boundaries.append({"q": q_num, "page": pg_idx, "y": y0})
                        print(f"  -> Found Q{q_num} on Page {pg_idx+1} at Y={y0:.0f}")
        
        return boundaries

    def render_and_crop(self, start_boundary, end_boundary=None):
        """
        Crops content between start_boundary and end_boundary.
        Handles multi-page questions by stitching.
        """
        images = []
        
        start_pg = start_boundary['page']
        start_y = start_boundary['y'] - 10 # Padding above
        
        end_pg = end_boundary['page'] if end_boundary else len(self.doc) - 1
        end_y = end_boundary['y'] if end_boundary else None
        
        # Iterate pages involved
        for pg_idx in range(start_pg, end_pg + 1):
            page = self.doc[pg_idx]
            pix = page.get_pixmap(matrix=fitz.Matrix(2, 2)) # High res
            img = Image.open(io.BytesIO(pix.tobytes("png")))
            
            # Crop dims
            width, height = img.size
            crop_top = 0
            crop_bottom = height
            
            if pg_idx == start_pg:
                crop_top = max(0, start_y * 2) # *2 for matrix scaling
            
            if pg_idx == end_pg and end_y is not None:
                # If end_y is on this page, cut there
                crop_bottom = min(height, (end_y - 10) * 2)
            
            # Actual Crop
            if crop_bottom > crop_top:
                cropped = img.crop((0, crop_top, width, crop_bottom))
                images.append(cropped)
                
        if not images: return []
        return images

    def extract_structure_with_gemini(self, image, q_num):
        """
        Asks Gemini to find parts (a, b, i) and text content.
        """
        # Save temp for debugging
        img_path = os.path.join(PROCESSED_DIR, f"{self.paper_metadata['id']}_q{q_num}_stitched.png")
        image.save(img_path)
        
        print(f"  -> Analyzing Q{q_num} text with Gemini...")
        
        prompt = """
        This is an exam question. Transcribe it into a STRUCTURED format.
        Identify every sub-part (e.g. (a), (b), (i), (ii)).
        
        Return a JSON list:
        [
            {
                "part_label": "a", 
                "text_content": "Calculate the velocity..."
            },
            {
                "part_label": "b(i)", 
                "text_content": "State the formula..."
            }
        ]
        
        If there are no parts, return one item with "part_label": "main".
        Include ALL text.
        """
        
        retries = 0
        max_retries = 3
        
        while retries < max_retries:
            try:
                response = self.model.generate_content([prompt, image])
                text = response.text
                 # Sanitize JSON
                if "```json" in text:
                    text = text.split("```json")[1].split("```")[0]
                elif "```" in text:
                    text = text.split("```")[1].split("```")[0]
                
                return json.loads(text)
            except Exception as e:
                msg = f"Gemini Error on Q{q_num} (Attempt {retries+1}): {e}"
                print(msg)
                if "429" in str(e):
                    print("  -> Rate Limit hit. Waiting 60s...")
                    time.sleep(60)
                    retries += 1
                else:
                    return [{"part_label": "main", "text_content": "Error extracting text."}]
        
        return [{"part_label": "main", "text_content": "Error extracting text (Rate Limit)."}]

    def upload_image(self, image, filename):
        # Save to buffer
        buf = io.BytesIO()
        image.save(buf, format="PNG")
        buf.seek(0)
        
        path = f"{self.paper_metadata['year']}/{self.paper_metadata['id']}/{filename}"
        
        try:
            # Upload (Upsert)
            supabase.storage.from_("paper-images").upload(
                path,
                buf.read(),
                {"content-type": "image/png", "upsert": "true"}
            )
            # Get Public URL
            return supabase.storage.from_("paper-images").get_public_url(path)
        except Exception as e:
            print(f"  [Error] Storage Upload Failed: {e}")
            return ""

    
    def run(self, force=False):
        print(f"Processing {self.filename}...")
        if force:
            self.clear_previous_data()
        # self.clear_previous_data() # DISABLE CLEAR for Resume
        self.ensure_paper_exists()
        
        boundaries = self.get_question_boundaries()
        
        for i, b in enumerate(boundaries):
            q_num = b['q']
            print(f"--- Q{q_num} ---")
            
            # Check if Question exists
            existing_q = supabase.table("questions").select("id").eq("paper_id", self.paper_metadata['id']).eq("question_number", q_num).execute()
            q_id = None
            
            if existing_q.data:
                q_id = existing_q.data[0]['id']
                print(f"  [Info] Question {q_num} already exists (ID: {q_id}). checking parts...")
                
                # Check Parts
                parts = supabase.table("question_parts").select("*").eq("question_id", q_id).execute().data
                if parts:
                    # Check if error
                    is_error = any("Error extracting text" in p['text_content'] for p in parts)
                    if not is_error:
                        print(f"  [Info] Valid parts exist. Skipping.")
                        continue
                    else:
                        print(f"  [Info] Parts contain errors. Retrying text generation...")
                        # Delete bad parts
                        supabase.table("question_parts").delete().eq("question_id", q_id).execute()
                else:
                    print(f"  [Info] No parts found. Generating text...")
            
            # If we are here, we need to process.
            # Determine End Boundary
            next_b = boundaries[i+1] if i+1 < len(boundaries) else None
            
            # 1. Image Processing
            images_list = self.render_and_crop(b, next_b)
            if not images_list:
                continue

            # Save locally for user inspection
            local_debug_dir = os.path.join(BASE_DIR, "debug_images", self.filename.replace(".pdf", ""))
            os.makedirs(local_debug_dir, exist_ok=True)
            
            uploaded_urls = []
            
            for idx, img in enumerate(images_list):
                 # Save local
                local_path = os.path.join(local_debug_dir, f"q{q_num}_p{idx+1}.png")
                img.save(local_path)
                print(f"  [Saved] {local_path}")
                
                # Upload
                img_filename = f"q{q_num}_p{idx+1}.png"
                url = self.upload_image(img, img_filename)
                uploaded_urls.append(url)
            
            # 3. Insert Question (Parent)
            q_row = {
                "paper_id": self.paper_metadata['id'],
                "question_number": q_num,
                "sequence_order": i + 1
            }
            try:
                # Upsert Question using unique constraint
                q_res = supabase.table("questions").upsert(q_row, on_conflict="paper_id,question_number").execute()
                q_id = q_res.data[0]['id']
            except Exception as e:
                print(f"DB Error inserting Question {q_num}: {e}")
                continue

            # 4. Insert Image Records
            # Delete output of previous runs for this question to avoid duplicates if re-running
            try:
                supabase.table("question_images").delete().eq("question_id", q_id).execute()
            except:
                pass

            for idx, url in enumerate(uploaded_urls):
                try:
                    supabase.table("question_images").insert({
                        "question_id": q_id,
                        "image_url": url,
                        "page_offset": idx
                    }).execute()
                except Exception as e:
                    print(f"DB Error inserting Image {idx}: {e}")

            # 5. Text Analysis & Embedding
            # For text extraction, if there are multiple images, we might want to stitch them temporarily 
            # just for the AI to read the whole context at once.
            if len(images_list) > 1:
                total_height = sum(i.height for i in images_list)
                max_width = max(i.width for i in images_list)
                stitched_for_ai = Image.new('RGB', (max_width, total_height), (255, 255, 255))
                y_offset = 0
                for i in images_list:
                    stitched_for_ai.paste(i, (0, y_offset))
                    y_offset += i.height
                parts = self.extract_structure_with_gemini(stitched_for_ai, q_num)
            else:
                parts = self.extract_structure_with_gemini(images_list[0], q_num)
            
            # Delete old parts before inserting new ones
            try:
                supabase.table("question_parts").delete().eq("question_id", q_id).execute()
            except:
                pass

            for p in parts:
                p_text = p.get('text_content', '')
                p_label = p.get('part_label', 'main')
                
                # Embedding
                try:
                    emb_res = genai.embed_content(
                        model=self.embedding_model,
                        content=p_text,
                        task_type="retrieval_document"
                    )
                    embedding = emb_res['embedding']
                except:
                    embedding = [0.0] * 3072 # 3072 dims
                
                # Insert Part
                try:
                    supabase.table("question_parts").insert({
                        "question_id": q_id,
                        "part_label": p_label,
                        "text_content": p_text,
                        "embedding": embedding
                    }).execute()
                except Exception as e:
                     print(f"DB Error inserting Part: {e}")
            
            print(f"  [OK] Completed Q{q_num}")
            time.sleep(30) # Increased delay to 30s for safety

if __name__ == "__main__":
    import sys
    
    # Ensure env var is set for all calls
    if api_key:
        os.environ["GOOGLE_API_KEY"] = api_key
    
    # Check for CLI argument
    force_run = "--force" in sys.argv
    target = None
    
    # Simple arg parsing
    for arg in sys.argv[1:]:
        if arg != "--force":
            target = arg
            break
            
    if target:
        path = os.path.join(DATA_DIR, target)
        if not os.path.exists(path):
            path = target # Try absolute
            
        if os.path.exists(path):
            ingester = IngestionV2(path)
            ingester.run(force=force_run)
        else:
            print(f"File not found: {path}")
            print(f"Usage: python backend/scripts/ingest_v2.py <filename> [--force]")
    else:
        # scan data dir for pdfs
        files = [f for f in os.listdir(DATA_DIR) if f.endswith(".pdf")]
        
        if len(files) > 0:
            target = "0625_s25_qp_41.pdf" 
            if target in files:
                path = os.path.join(DATA_DIR, target)
                ingester = IngestionV2(path)
                ingester.run(force=force_run)
            else:
                print(f"{target} not found. Running first available.")
                path = os.path.join(DATA_DIR, files[0])
                ingester = IngestionV2(path)
                ingester.run(force=force_run)
        else:
            print("No PDF files found in backend/data/")
