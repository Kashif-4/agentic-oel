import os
from dotenv import load_dotenv
from supabase import create_client

# Add backend to path
import sys
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

load_dotenv(dotenv_path=os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '.env'))

url = os.getenv("SUPABASE_URL")
key = os.getenv("SUPABASE_KEY")

supabase = create_client(url, key)

def verify_data():
    print("\n--- Verifying Detailed Ingestion ---")
    
    # Check Questions
    questions = supabase.table("questions").select("*").order("question_number").execute().data
    print(f"Total Questions: {len(questions)}")
    
    total_parts = 0
    total_images = 0
    
    for q in questions:
        # Check Image
        images = supabase.table("question_images").select("*").eq("question_id", q['id']).execute().data
        total_images += len(images)
        img_status = "[OK]" if (images and "supabase.co" in images[0]['image_url']) else "[MISSING]"
        
        # Check Parts
        parts = supabase.table("question_parts").select("part_label, text_content, embedding").eq("question_id", q['id']).execute().data
        total_parts += len(parts)
        
        import json
        
        check_dims = 3072
        
        parsed_parts = []
        for p in parts:
            emb = p['embedding']
            if isinstance(emb, str):
                try:
                    emb = json.loads(emb)
                except:
                    pass
            parsed_parts.append(len(emb))

        has_embed = all(l == check_dims for l in parsed_parts) if parts else False
        got_len = parsed_parts[0] if parsed_parts else 0
        embed_status = f"OK ({check_dims} dims)" if has_embed else f"BAD EMBED (Got {got_len})"
        
        print(f"Q{q['question_number']}: Img={img_status} | Parts={len(parts)} ({embed_status})")
        
        # Print sample content for all questions
        if parts:
            print(f"  Sample Text: \"{parts[0]['text_content'][:60].replace(chr(10), ' ')}...\"")


    print(f"\nSummary: {len(questions)} Questions, {total_images} Images, {total_parts} Searchable Parts.")

if __name__ == "__main__":
    verify_data()
