"""
Mark Scheme Ingestion Pipeline
Processes mark scheme PDFs → crops question mark points → embeds → stores in Supabase.

Usage:
    python ingest_markschemes.py --folder path/to/ms/pdfs
"""

import os
import sys
import fitz  # PyMuPDF
import base64
import json
import argparse
from pathlib import Path

import google.generativeai as genai
from supabase import create_client
from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(__file__), '..', '.env'))

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")
GEMINI_KEY   = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_GENERATIVE_AI_API_KEY")

genai.configure(api_key=GEMINI_KEY)
supabase = create_client(SUPABASE_URL, SUPABASE_KEY)

EMBED_MODEL = "models/gemini-embedding-001"
VLM_MODEL   = "models/gemini-1.5-flash"   # for reading mark scheme images


def pdf_to_images(pdf_path: str, dpi: int = 150):
    """Convert each PDF page to a PIL-compatible bytes object."""
    doc = fitz.open(pdf_path)
    images = []
    for page in doc:
        mat = fitz.Matrix(dpi / 72, dpi / 72)
        pix = page.get_pixmap(matrix=mat)
        images.append(pix.tobytes("png"))
    doc.close()
    return images


def describe_mark_scheme_page(image_bytes: bytes, paper_id: str) -> list[dict]:
    """
    Send a mark scheme page image to Gemini Vision.
    Returns a list of {question_number, part, mark_points, total_marks, content_text}
    """
    model = genai.GenerativeModel(VLM_MODEL)
    prompt = f"""
You are reading a Cambridge IGCSE mark scheme page for paper {paper_id}.
Extract ALL mark scheme entries from this page.

For each question/sub-question return a JSON object:
{{
  "question_number": <int>,
  "part": "<letter or null>",
  "mark_points": ["<point 1>", "<point 2>", ...],
  "total_marks": <int>,
  "content_text": "<full text of the mark scheme entry>"
}}

Return ONLY a JSON array of these objects, no explanation.
If no mark scheme entries found, return [].
"""
    import PIL.Image
    import io
    img = PIL.Image.open(io.BytesIO(image_bytes))
    response = model.generate_content([prompt, img])
    text = response.text.strip()
    # Clean up markdown fences
    if text.startswith("```"):
        text = text.split("```")[1]
        if text.startswith("json"):
            text = text[4:]
    try:
        return json.loads(text)
    except Exception:
        print(f"  [VLM parse error] Could not parse: {text[:100]}")
        return []


def embed_text(text: str) -> list[float] | None:
    try:
        result = genai.embed_content(
            model=EMBED_MODEL,
            content=text,
            task_type="retrieval_document",
            title="Mark Scheme"
        )
        return result["embedding"]
    except Exception as e:
        print(f"  [Embed error] {e}")
        return None


def parse_paper_id_from_filename(filename: str) -> str:
    """Extract paper_id from filename like 0625_m23_ms_32.pdf -> 0625_m23_qp_32"""
    name = Path(filename).stem  # e.g. 0625_m23_ms_32
    return name.replace("_ms_", "_qp_")


def ingest_ms_pdf(pdf_path: str):
    """Full pipeline: PDF -> images -> VLM -> embed -> Supabase."""
    filename = os.path.basename(pdf_path)
    paper_id = parse_paper_id_from_filename(filename)
    print(f"\n[Processing] {filename} -> paper_id: {paper_id}")

    images = pdf_to_images(pdf_path)
    total_inserted = 0

    for page_num, img_bytes in enumerate(images, 1):
        print(f"  Page {page_num}/{len(images)}")
        entries = describe_mark_scheme_page(img_bytes, paper_id)

        for entry in entries:
            q_num = entry.get("question_number")
            if not q_num:
                continue

            content = entry.get("content_text", "")
            if not content:
                continue

            embedding = embed_text(content)
            if not embedding:
                continue

            row = {
                "paper_id":        paper_id,
                "question_number": q_num,
                "part":            entry.get("part"),
                "mark_points":     entry.get("mark_points", []),
                "total_marks":     entry.get("total_marks"),
                "content_text":    content,
                "embedding":       embedding,
            }

            try:
                # Upsert to avoid duplicates
                supabase.table("mark_schemes").upsert(
                    row,
                    on_conflict="paper_id,question_number,part"
                ).execute()
                total_inserted += 1
                print(f"    -> Stored Q{q_num}{entry.get('part','')}: {len(entry.get('mark_points',[]))} mark points")
            except Exception as e:
                print(f"    [DB error] {e}")

    print(f"  Done: {total_inserted} entries stored for {filename}")
    return total_inserted


def main():
    parser = argparse.ArgumentParser(description="Ingest mark scheme PDFs into Supabase")
    parser.add_argument("--folder", required=True, help="Folder containing MS PDFs")
    parser.add_argument("--limit", type=int, default=999, help="Max PDFs to process")
    args = parser.parse_args()

    folder = Path(args.folder)
    pdfs = sorted(folder.glob("*ms*.pdf"))[:args.limit]

    if not pdfs:
        print(f"No mark scheme PDFs found in {folder}")
        return

    print(f"Found {len(pdfs)} mark scheme PDFs to process")
    for pdf in pdfs:
        ingest_ms_pdf(str(pdf))

    print("\n=== Ingestion Complete ===")


if __name__ == "__main__":
    main()
