import os
import re
import fitz  # PyMuPDF
from PIL import Image
import json
from groq import Groq
import io
import time
from dotenv import load_dotenv

load_dotenv()

# --- CONFIGURATION ---
DATA_DIR = os.path.join(os.path.dirname(__file__), "..", "data")
PDF_DIR = DATA_DIR
PROCESSED_DIR = os.path.join(DATA_DIR, "processed_v3")

os.makedirs(PROCESSED_DIR, exist_ok=True)

# Standard Subject Configurations
SUBJECT_CONFIGS = {
    "0625": {
        "name": "Physics",
        "topics": [
            "Kinematics", "Dynamics", "Mass, Weight & Density", "Turning Effects of Forces",
            "Deformation", "Momentum", "Energy, Work & Power", "Pressure", "Thermal Physics",
            "Waves", "Light & Sound", "Electricity & DC Circuits", "Magnetism & Electromagnetism",
            "Nuclear Physics", "Space Physics", "General / Uncategorized"
        ]
    },
    "0610": {
        "name": "Biology",
        "topics": ["Cells", "Movement in & out of cells", "Biological Molecules", "Enzymes", "Plant Nutrition", "Human Nutrition", "Transport in plants", "Transport in animals", "Diseases and immunity", "Gas exchange", "Respiration", "Coordination", "Drugs", "Reproduction", "Inheritance", "Variation", "Organisms", "Human influences", "General / Uncategorized"]
    },
    "0620": {
        "name": "Chemistry",
         "topics": ["States of matter", "Atoms, elements, compounds", "Stoichiometry", "Electrochemistry", "Chemical energetics", "Chemical reactions", "Acids, bases, salts", "Periodic Table", "Metals", "Chemistry of the environment", "Organic chemistry", "Experimental techniques", "General / Uncategorized"]
    },
    "0580": {
        "name": "Mathematics",
        "topics": ["Number", "Algebra", "Graphs", "Coordinate geometry", "Geometry", "Mensuration", "Trigonometry", "Vectors", "Probability", "Statistics", "General / Uncategorized"]
    }
}

class IngestV3:
    def __init__(self, pdf_path):
        self.pdf_path = pdf_path
        self.doc = fitz.open(pdf_path)
        self.metadata = self.parse_filename(os.path.basename(pdf_path))
        self.subject_config = SUBJECT_CONFIGS.get(self.metadata['subject_code'], SUBJECT_CONFIGS["0625"]) # default to Physics
        
        # Initialize Groq for Pass 3
        self.groq_client = Groq(api_key=os.environ.get("GROQ_API_KEY"))
        self.vlm_model = "llama-3.2-90b-vision-preview"  # Groq's super fast vision model
        
    def parse_filename(self, filename):
        # Format: 0625_s24_qp_41.pdf
        parts = filename.replace('.pdf', '').split('_')
        subject_code = parts[0]
        season_year = parts[1] # s24
        paper_type = parts[2] # qp
        variant = parts[3] # 41
        
        season = season_year[0]
        year = "20" + season_year[1:]
        paper_number = int(variant[0])
        
        return {
            "id": filename.replace('.pdf', ''),
            "subject_code": subject_code,
            "season": season,
            "year": int(year),
            "paper_number": paper_number,
            "variant": variant
        }

    # ==========================================
    # PASS 1: DETERMINISTIC GEOMETRY PARSING
    # ==========================================
    def pass_1_structural_scan(self):
        """
        Scans all pages using PyMuPDF to find exact coordinates of questions.
        Ignores headers, footers, and visual noise deterministically.
        Returns a list of question geometries spanning pages.
        """
        print(f"\\n--- PASS 1: Scanning {self.metadata['id']} ---")
        
        question_blocks = []
        current_question = None
        
        for page_num in range(1, len(self.doc) - 1): # Skip cover and last page usually blank
            page = self.doc[page_num]
            blocks = page.get_text("blocks")
            
            # Sort blocks top-to-bottom
            blocks.sort(key=lambda b: b[1]) 
            
            page_rect = page.rect
            height = page_rect.height
            
            # 1. Define Exclusion Zones (Dynamic Margins)
            # Typically Cambridge top 6% and bottom 10% contain barcodes/page nums
            top_margin = height * 0.055
            bottom_margin = height * 0.90
            
            for b in blocks:
                x0, y0, x1, y1, text, block_no, block_type = b
                
                # Ignore images in text extraction pass
                if block_type != 0: continue 
                
                # Ignore Anything in the margins
                if y0 < top_margin or y1 > bottom_margin:
                    continue
                    
                text = text.strip()
                if not text: continue
                
                # Ignore noise
                if "Turn over" in text or "UCLES" in text or re.match(r'^\d{4}/\d{2}/[A-Z]/[A-Z]/\d{2}$', text):
                    continue
                
                # 2. Identify Question Starts with Regex
                # Cambridge: "1 \n", "2 \n"
                match = re.match(r'^(\d+)\s+', text)
                
                if match:
                    # Is this a new question or just a strange number?
                    # We employ logical sequence checking
                    q_num = int(match.group(1))
                    
                    if current_question is None:
                        # First question ever found
                        if q_num == 1:
                            print(f"  Found Q{q_num} on Page {page_num} at Y: {y0:.1f}")
                            current_question = {
                                "q_num": q_num,
                                "pages": [{"page_num": page_num, "y_start": y0, "y_end": bottom_margin}]
                            }
                    else:
                        # Does this logically follow the previous question?
                        # Rule: It must be exactly previous + 1 to prevent Figure hallucination
                        if q_num == current_question["q_num"] + 1:
                            print(f"  Found Q{q_num} on Page {page_num} at Y: {y0:.1f}")
                            
                            # Close the previous question on this exact line
                            current_question["pages"][-1]["y_end"] = y0 - 10 # 10px buffer
                            question_blocks.append(current_question)
                            
                            # Start new question
                            current_question = {
                                "q_num": q_num,
                                "pages": [{"page_num": page_num, "y_start": y0, "y_end": bottom_margin}]
                            }
                else:
                    # If we are inside a question, but this is a new page, extend the question!
                    if current_question and len(current_question["pages"]) > 0 and current_question["pages"][-1]["page_num"] != page_num:
                         print(f"  Extending Q{current_question['q_num']} onto Page {page_num}")
                         current_question["pages"].append({"page_num": page_num, "y_start": top_margin, "y_end": bottom_margin})
                         
        # Close the last question found
        if current_question:
            question_blocks.append(current_question)
            
        return question_blocks

    # ==========================================
    # PASS 2: PRECISION CROPPING & STITCHING
    # ==========================================
    def pass_2_crop_and_stitch(self, question_blocks):
        print(f"\n--- PASS 2: Cropping & Stitching ---")
        DPI = 150
        ratio = DPI / 72.0
        
        final_images = []
        for q in question_blocks:
            q_num = q["q_num"]
            slices = []
            
            for p in q["pages"]:
                page_num = p["page_num"]
                
                # Fetch page as high-res image
                page = self.doc[page_num]
                pix = page.get_pixmap(dpi=DPI)
                img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
                
                # We need some top/bottom padding so cuts aren't perfectly tight on the text
                PADDING = 10 
                
                crop_y0 = max(0, (p["y_start"] - PADDING) * ratio)
                crop_y1 = min(img.height, (p["y_end"] + PADDING) * ratio)
                
                slice_img = img.crop((0, crop_y0, img.width, crop_y1))
                slices.append(slice_img)
                
            # Stitch slices together vertically
            total_height = sum(s.height for s in slices)
            width = slices[0].width
            
            stitched = Image.new('RGB', (width, total_height), color=(255, 255, 255))
            y_offset = 0
            for s in slices:
                stitched.paste(s, (0, int(y_offset)))
                y_offset += s.height
                
            # Save
            output_path = os.path.join(PROCESSED_DIR, f"{self.metadata['id']}_q{q_num}.png")
            stitched.save(output_path)
            print(f"  Saved Q{q_num} image -> {os.path.basename(output_path)} ({len(slices)} slices spliced)")
            
            final_images.append({
                "q_num": q_num,
                "image_path": output_path
            })
            
        return final_images

if __name__ == "__main__":
    # Test on a specific paper
    test_pdf = os.path.join(PDF_DIR, "0625_s24_qp_41.pdf")
    if os.path.exists(test_pdf):
        pipeline = IngestV3(test_pdf)
        
        # Pass 1: Geometry
        blocks = pipeline.pass_1_structural_scan()
        print(f"\nFound {len(blocks)} questions logically.")
        
        # Pass 2: Pixels
        images = pipeline.pass_2_crop_and_stitch(blocks)
    else:
        print("Please ensure PDF exists at:", test_pdf)
