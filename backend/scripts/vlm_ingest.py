import os
import glob
import sqlite3
import json
import base64
import time
from PIL import Image
import io
import requests
from dotenv import load_dotenv

# Ensure we're running from the right directory context
_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
_BACKEND_DIR = os.path.dirname(_SCRIPT_DIR)
load_dotenv(dotenv_path=os.path.join(_BACKEND_DIR, '.env'))

from pipeline_manager import DATA_DIR, update_status, DB_PATH
from vector_store import VectorStore

# Init Gemini
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_GENERATIVE_AI_API_KEY")
if not GEMINI_API_KEY:
    raise ValueError("GEMINI_API_KEY missing from .env")

PROCESSED_DIR = os.path.join(DATA_DIR, "extracted_v3")

def get_base64_image(image_path):
    with open(image_path, "rb") as f:
        return base64.b64encode(f.read()).decode('utf-8')

def parse_filename(filename):
    """Parses 0625_m23_qp_32.pdf to metadata."""
    parts = filename.replace('.pdf', '').split('_')
    subject_code = parts[0]
    season_yr = parts[1]
    pv = parts[3]
    
    return {
        "id": filename.replace('.pdf', ''),
        "subject_code": subject_code,
        "season": season_yr[0],
        "year": int("20" + season_yr[1:]),
        "paper_number": int(pv[0]),
        "variant": int(pv[1]) if len(pv) > 1 else 0
    }

def analyze_image_with_vlm(image_path, paper_meta, q_num):
    """
    Pass 3: RAG-focused Gemini VLM Semantic Extraction
    Uses gemini-2.0-flash-lite with smart retry-after handling.
    """
    PHYSICS_TOPICS = [
         "Kinematics", "Dynamics", "Mass, Weight & Density", "Turning Effects of Forces",
         "Deformation", "Momentum", "Energy, Work & Power", "Pressure", "Thermal Physics",
         "Waves", "Light & Sound", "Electricity & DC Circuits", "Magnetism & Electromagnetism",
         "Nuclear Physics", "Space Physics", "General / Uncategorized"
    ]
    
    prompt = f"""You are a specialized RAG Physics Data Extractor. 
Analyze the provided image. It is ONLY Question {q_num} from a Cambridge exam.

Return a JSON object with this exact structure:
{{
    "content_description": "A very detailed text transcription of the entire question, including all text blocks and answer lines. If there is a diagram, explicitly describe the shapes (e.g. 'Parabolic curve', 'Beaker and bunsen burner') to help visually impaired students search for those physical objects. Convert complex math to readable text.",
    "topics": ["topic1", "topic2"]
}}

APPROVED TOPIC LIST:
{json.dumps(PHYSICS_TOPICS)}

RULES:
1. "content_description" MUST be a single string. Strip out newline characters and use spaces instead.
2. "topics" MUST exactly match strings from the APPROVED TOPIC LIST. 
3. Do NOT guess the Question number, I already told you it is Question {q_num}. Just describe the image content accurately.
4. Return ONLY valid JSON. No markdown fences, no extra text.
"""

    b64_image = get_base64_image(image_path)
    
    # gemini-flash-lite-latest = Gemini 3.1 Flash Lite: 500 RPD / 15 RPM on free tier
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-flash-lite-latest:generateContent?key={GEMINI_API_KEY}"
    
    payload = {
        "contents": [{
            "parts": [
                {"text": prompt},
                {
                    "inline_data": {
                        "mime_type": "image/png",
                        "data": b64_image
                    }
                }
            ]
        }],
        "generationConfig": {
            "temperature": 0.1,
            "response_mime_type": "application/json"
        }
    }
    
    headers = {"Content-Type": "application/json"}
    
    max_retries = 6  # More retries since we now properly wait
    for attempt in range(max_retries):
        try:
            response = requests.post(url, headers=headers, json=payload, timeout=60)
            
            if response.status_code == 429:
                # Parse retry delay from the response body
                retry_delay = 15  # default fallback
                try:
                    err_json = response.json()
                    for detail in err_json.get("error", {}).get("details", []):
                        if detail.get("@type", "").endswith("RetryInfo"):
                            delay_str = detail.get("retryDelay", "15s")
                            retry_delay = int(float(delay_str.replace("s", ""))) + 5
                            break
                except:
                    pass
                print(f"  [Attempt {attempt+1}] Rate limited. Waiting {retry_delay}s...", flush=True)
                time.sleep(retry_delay)
                continue
                
            if response.status_code != 200:
                print(f"  [Attempt {attempt+1}] HTTP Error {response.status_code}: {response.text[:200]}", flush=True)
                time.sleep(10)
                continue
                
            res_json = response.json()
            text = res_json['candidates'][0]['content']['parts'][0]['text']
            
            # Strip any accidental JSON fences
            if "```json" in text:
                text = text.split("```json")[1].split("```")[0]
            elif "```" in text:
                text = text.split("```")[1].split("```")[0]
            text = text.strip()
            
            try:
                data = json.loads(text)
                return data
            except:
                clean_text = text.replace('\\n', ' ').replace('\n', ' ')
                data = json.loads(clean_text)
                return data
                
        except Exception as e:
            print(f"  [Attempt {attempt+1}] Request Error: {e}", flush=True)
            time.sleep(10)
            
    raise Exception("Gemini API repeatedly failed.")

def process_extracted_files():
    print("Initializing Database Connections...", flush=True)
    vector_store = VectorStore()
    
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    cursor.execute("SELECT filename, questions_extracted FROM papers WHERE status = 'IMAGES_EXTRACTED' LIMIT 5")
    ready_papers = cursor.fetchall()
    conn.close()
    
    if not ready_papers:
        print("No papers with 'IMAGES_EXTRACTED' status ready for VLM.", flush=True)
        return
        
    print(f"Starting VLM Ingestion for {len(ready_papers)} papers...", flush=True)
    
    for row in ready_papers:
        filename, expected_q_count = row
        paper_id = filename.replace(".pdf", "")
        paper_meta = parse_filename(filename)
        
        print(f"\n[{filename}] Commencing Pass 3 (VLM & Supabase)", flush=True)
        update_status(filename, "VLM_INGESTING")
        
        if vector_store.supabase:
            try:
                print(f"  -> Upserting Paper Meta to Supabase...", flush=True)
                vector_store.supabase.table("papers").upsert({
                    "id": paper_meta["id"],
                    "subject_code": paper_meta["subject_code"],
                    "year": paper_meta["year"],
                    "season": paper_meta["season"],
                    "paper_number": paper_meta["paper_number"],
                    "variant": paper_meta["variant"]
                }).execute()
            except Exception as e:
                 print(f"Warning inserting paper {paper_id} to DB: {e}", flush=True)
                 
        image_pattern = os.path.join(PROCESSED_DIR, f"{paper_id}_q*.png")
        image_files = glob.glob(image_pattern)
        print(f"  -> Found {len(image_files)} image chunks to process.", flush=True)
        
        if not image_files:
             update_status(filename, "ERROR", error_message="Images missing from disk")
             continue
             
        vlm_success_count = 0
        
        for img_path in sorted(image_files):
            part = os.path.basename(img_path).replace(".png", "").split("_q")[-1]
            q_num = int(part)
            
            try:
                print(f"    ... Analyzing Q{q_num} with Gemini...", flush=True)
                vlm_data = analyze_image_with_vlm(img_path, paper_meta, q_num)
                content = vlm_data.get("content_description", f"Transcription of Question {q_num}")
                topics = vlm_data.get("topics", [])
                
                print(f"    ... Uploading Image Q{q_num} to Supabase...", flush=True)
                image_url = vector_store.upload_image(img_path)
                
                print(f"    ... Embedding Q{q_num} text...", flush=True)
                embedding = vector_store.embed_text(content)
                
                q_data = {
                    "paper_id": paper_id,
                    "question_number": q_num,
                    "part": "full",
                    "image_path": image_url or "",
                    "content_description": content,
                    "topic_tags": topics,
                    "embedding": embedding,
                    "sequence_order": q_num, 
                    "is_diagram": False
                }
                
                if vector_store.supabase:
                    print(f"    ... Saving record Q{q_num} to Supabase DB...", flush=True)
                    vector_store.supabase.table("questions").insert(q_data).execute()
                
                print(f"  [SUCCESS] Q{q_num} Ingested. Topics: {topics}", flush=True)
                vlm_success_count += 1
                time.sleep(4)  # 4s gap = max 15 RPM, within Gemini 3.1 Flash Lite free tier limit
                
            except Exception as e:
                print(f"  [ERROR] Q{q_num} Failed: {e}", flush=True)
                
        update_status(filename, "COMPLETED", vlm_completed=vlm_success_count)
        print(f"  >> Finished. {vlm_success_count}/{expected_q_count} questions ingested to Database.", flush=True)

if __name__ == "__main__":
    process_extracted_files()
