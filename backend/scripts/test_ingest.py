import os
import fitz
from PIL import Image
import io
from ingest import IngestionPipeline

def test_single_page():
    pdf_path = os.path.join("..", "data", "0625_s24_qp_41.pdf")
    if not os.path.exists(pdf_path):
        print(f"Error: {pdf_path} not found")
        return

    print(f"Testing ingestion on first page of {pdf_path}...")
    pipeline = IngestionPipeline(pdf_path)
    
    # Only process page 2 (usually the first real question page)
    page_num = 1 
    page = pipeline.doc.load_page(page_num)
    pix = page.get_pixmap(matrix=fitz.Matrix(1.5, 1.5))
    img_data = pix.tobytes("png")
    image = Image.open(io.BytesIO(img_data))
    
    print(f"Calling VLM for Page {page_num+1}...")
    questions = pipeline.analyze_page_with_gemini(image, page_num+1)
    
    if questions:
        print(f"SUCCESS: Found {len(questions)} questions")
        for q in questions:
            print(f"  - Q{q.get('question_number')}: Marks={q.get('marks')} Topics={q.get('topics')}")
            print(f"    Content snippet: {q.get('content')[:100]}...")
    else:
        print("FAILURE: No questions returned from VLM")

if __name__ == "__main__":
    test_single_page()
