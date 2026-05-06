import os
from dotenv import load_dotenv
from supabase import create_client

# Add backend to path
import sys
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

load_dotenv(dotenv_path=os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '.env'))

url = os.getenv("SUPABASE_URL")
key = os.getenv("SUPABASE_KEY")

if not url or not key:
    print("Error: SUPABASE_URL or SUPABASE_KEY missing.")
    exit(1)

supabase = create_client(url, key)

def verify_data():
    print("\n--- Verifying Papers ---")
    papers = supabase.table("papers").select("*").execute().data
    print(f"Papers found: {len(papers)}")
    for p in papers:
        print(f"  - {p['id']} ({p['year']} {p['season']})")

    print("\n--- Verifying Questions ---")
    questions = supabase.table("questions").select("*").order("question_number").execute().data
    print(f"Questions found: {len(questions)}")
    
    for q in questions:
        print(f"  - Q{q['question_number']} (Seq: {q['sequence_order']}) [ID: {q['id']}]")
        
        # Check Images
        images = supabase.table("question_images").select("*").eq("question_id", q['id']).execute().data
        print(f"    - Images: {len(images)}")
        for img in images:
            print(f"      - {img['image_url']}")
            
        # Check Parts
        parts = supabase.table("question_parts").select("part_label, text_content, embedding").eq("question_id", q['id']).execute().data
        print(f"    - Parts: {len(parts)}")
        for i, part in enumerate(parts):
            excerpt = part['text_content'][:50].replace('\n', ' ')
            has_embed = len(part['embedding']) > 0 if part['embedding'] else False
            print(f"      - {part['part_label']}: \"{excerpt}...\" (Embed: {has_embed})")
            

if __name__ == "__main__":
    verify_data()
