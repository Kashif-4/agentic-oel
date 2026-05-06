import fitz
import os
import re

# Adjust path as needed
PDF_PATH = os.path.join(os.path.dirname(__file__), "../data/0625_s25_qp_41.pdf") 

def analyze_pdf_structure(pdf_path):
    if not os.path.exists(pdf_path):
        print(f"File not found: {pdf_path}")
        return

    doc = fitz.open(pdf_path)
    print(f"analyzing {os.path.basename(pdf_path)} ({len(doc)} pages)...")

    question_map = []
    
    for page_num, page in enumerate(doc):
        # Get words: (x0, y0, x1, y1, "word", block_no, line_no, word_no)
        words = page.get_text("words")
        
        # Sort by Y then X
        words.sort(key=lambda w: (w[1], w[0]))
        
        # Look for potential question numbers
        for w in words:
            x0, y0, x1, y1, text, block, line, word = w
            
            # Left margin check (usually < 60pts for Question numbers in Cambridge)
            if x0 < 60:
                # Regex for standalone number
                if re.match(r'^\d+$', text):
                    # It's a candidate.
                    # Cambridge papers often put marks [2] on the right, ensure we don't catch those (x0 would be high)
                    # But we already filtered x0 < 60.
                    
                    print(f"Page {page_num+1} | Found '{text}' at X={x0:.1f}, Y={y0:.1f}")
                    question_map.append({"q": int(text), "p": page_num+1, "y": y0})

    # Validate sequence
    print("\n--- Sequence Check ---")
    current_q = 0
    for item in question_map:
        if item['q'] == current_q + 1:
            print(f"✅ Q{item['q']} found on Page {item['p']}")
            current_q = item['q']
        elif item['q'] == current_q:
            print(f"⚠️ Duplicate Q{item['q']} (maybe repeated on next page or false positive?)")
        else:
            print(f"❌ GAP/JUMP: Expected Q{current_q+1}, found Q{item['q']} on Page {item['p']}")
            current_q = item['q'] # Reset to found

if __name__ == "__main__":
    analyze_pdf_structure(PDF_PATH)
