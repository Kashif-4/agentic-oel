import os
import glob
import re
import fitz  # PyMuPDF
from PIL import Image
from pipeline_manager import DATA_DIR, update_status
import sqlite3
from pipeline_manager import DB_PATH

PROCESSED_DIR = os.path.join(DATA_DIR, "extracted_v3")
os.makedirs(PROCESSED_DIR, exist_ok=True)

class ImageExtractor:
    def __init__(self, pdf_path):
        self.pdf_path = pdf_path
        self.doc = fitz.open(pdf_path)
        self.metadata = self.parse_filename(os.path.basename(pdf_path))
        
    def parse_filename(self, filename):
        parts = filename.replace('.pdf', '').split('_')
        if len(parts) >= 4:
             return {
                 "id": filename.replace('.pdf', ''),
                 "subject_code": parts[0],
                 "variant": parts[3]
             }
        return {"id": filename.replace('.pdf', '')}

    def pass_1_structural_scan(self):
        question_blocks = []
        current_question = None
        
        for page_num in range(1, len(self.doc)): 
            page = self.doc[page_num]
            blocks = page.get_text("blocks")
            blocks.sort(key=lambda b: b[1]) 
            
            height = page.rect.height
            top_margin = height * 0.055
            bottom_margin = height * 0.90
            
            for b in blocks:
                x0, y0, x1, y1, text, block_no, block_type = b
                if block_type != 0: continue 
                
                if y0 < top_margin or y1 > bottom_margin: continue
                    
                text = text.strip()
                if not text: continue
                if "Turn over" in text or "UCLES" in text or re.match(r'^\d{4}/\d{2}/[A-Z]/[A-Z]/\d{2}$', text):
                    continue
                
                match = re.match(r'^(\d+)\s+', text)
                if match:
                    q_num = int(match.group(1))
                    if current_question is None:
                        if q_num == 1:
                            current_question = {"q_num": q_num, "pages": [{"page_num": page_num, "y_start": y0, "y_end": bottom_margin}]}
                    else:
                        if q_num == current_question["q_num"] + 1:
                            # If the new question starts on a different page than the last recorded page for the current question
                            if current_question["pages"][-1]["page_num"] != page_num:
                                # Add the new page up to this new question
                                current_question["pages"].append({"page_num": page_num, "y_start": top_margin, "y_end": bottom_margin})
                                
                            current_question["pages"][-1]["y_end"] = y0 - 10 
                            question_blocks.append(current_question)
                            current_question = {"q_num": q_num, "pages": [{"page_num": page_num, "y_start": y0, "y_end": bottom_margin}]}
                else:
                    if current_question and len(current_question["pages"]) > 0 and current_question["pages"][-1]["page_num"] != page_num:
                         current_question["pages"].append({"page_num": page_num, "y_start": top_margin, "y_end": bottom_margin})
                         
        if current_question:
            question_blocks.append(current_question)
            
        return question_blocks

    def pass_2_crop_and_stitch(self, question_blocks):
        DPI = 150
        ratio = DPI / 72.0
        final_images = []
        
        for q in question_blocks:
            q_num = q["q_num"]
            slices = []
            
            try:
                for p in q["pages"]:
                    page_num = p["page_num"]
                    page = self.doc[page_num]
                    pix = page.get_pixmap(dpi=DPI)
                    img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
                    
                    PADDING = 10 
                    crop_y0 = max(0, (p["y_start"] - PADDING) * ratio)
                    crop_y1 = min(img.height, (p["y_end"] + PADDING) * ratio)
                    
                    slice_img = img.crop((0, crop_y0, img.width, crop_y1))
                    slices.append(slice_img)
                    
                if not slices: continue
                    
                total_height = sum(s.height for s in slices)
                width = slices[0].width
                
                stitched = Image.new('RGB', (width, total_height), color=(255, 255, 255))
                y_offset = 0
                for s in slices:
                    stitched.paste(s, (0, int(y_offset)))
                    y_offset += s.height
                    
                output_path = os.path.join(PROCESSED_DIR, f"{self.metadata['id']}_q{q_num}.png")
                stitched.save(output_path)
                final_images.append(output_path)
            except Exception as e:
                print(f"Error stitching Q{q_num}: {e}")
                
        return final_images

def process_pending_files():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT filename FROM papers WHERE status = 'PENDING' LIMIT 5") 
    pending = cursor.fetchall()
    conn.close()
    
    if not pending:
        print("No pending PDFs to extract.")
        return

    print(f"Starting extraction for {len(pending)} PDFs...")
    
    for row in pending:
        filename = row[0]
        # Search for the actual path in data dir
        search_paths = glob.glob(os.path.join(DATA_DIR, "**", filename), recursive=True)
        if not search_paths:
            update_status(filename, 'ERROR', error_message="File not found")
            continue
            
        file_path = search_paths[0]
        print(f"\nProcessing: {filename}")
        update_status(filename, 'EXTRACTING')
        
        try:
            extractor = ImageExtractor(file_path)
            blocks = extractor.pass_1_structural_scan()
            
            if not blocks:
                # E.g., Mark Schemes or irregular formats
                update_status(filename, 'FAILED', error_message="No questions found via regex")
                print(f"  Failed: No questions found strictly starting with '1'. Might be a mark scheme.")
                continue
                
            images_saved = extractor.pass_2_crop_and_stitch(blocks)
            update_status(filename, 'IMAGES_EXTRACTED', questions_extracted=len(images_saved))
            print(f"  Success: Extracted {len(images_saved)} questions perfectly.")
            
        except Exception as e:
            print(f"  Error: {e}")
            update_status(filename, 'ERROR', error_message=str(e))

if __name__ == "__main__":
    process_pending_files()
