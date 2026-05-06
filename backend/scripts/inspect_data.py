import os
import sys
from dotenv import load_dotenv
from supabase import create_client

# Load env from backend directory
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
load_dotenv(dotenv_path=os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '.env'))

url = os.getenv("SUPABASE_URL")
key = os.getenv("SUPABASE_KEY")

if not url or not key:
    print("Error: SUPABASE_URL or SUPABASE_KEY missing.")
    exit(1)

supabase = create_client(url, key)

def inspect_questions():
    print("Fetching last 20 inserted questions...\n")
    
    # Select specific columns to show the user
    response = supabase.table("questions") \
        .select("paper_id, question_number, part, sequence_order, is_diagram, image_path, content_description") \
        .order("created_at", desc=True) \
        .limit(20) \
        .execute()
        
    rows = response.data
    if not rows:
        print("No questions found in DB.")
        return

    print(f"{'Paper ID':<15} | {'Q#':<3} | {'Part':<4} | {'Seq':<3} | {'Diag?':<5} | {'Image Path':<50}")
    print("-" * 100)
    
    for r in rows:
        # Truncate image path for display
        img = r.get('image_path', '')
        if len(img) > 47: img = "..." + img[-47:]
        
        print(f"{r['paper_id']:<15} | {r['question_number']:<3} | {r.get('part') or '':<4} | {r['sequence_order']:<3} | {str(r['is_diagram']):<5} | {img:<50}")

    print("\n--- Explanation ---")
    print("Metadata stored per row:")
    print("1. paper_id: The specific exam (e.g. 0625_s25_41)")
    print("2. question_number: The question this content belongs to.")
    print("3. part: The specific sub-part (a, b, i).")
    print("4. sequence_order: The exact order this block appeared in the PDF.")
    print("5. is_diagram: True if it's a visual, False if text.")

if __name__ == "__main__":
    inspect_questions()
