import os
import sys
import csv
from dotenv import load_dotenv
from supabase import create_client

# Add backend to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
load_dotenv(dotenv_path=os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '.env'))

url = os.getenv("SUPABASE_URL")
key = os.getenv("SUPABASE_KEY")

if not url or not key:
    print("Error: SUPABASE_URL or SUPABASE_KEY missing.")
    exit(1)

supabase = create_client(url, key)

def dump_questions():
    print("Fetching ALL questions from DB...")
    
    # Supabase limits return rows (default 1000), so we might need pagination if huge.
    # For now, 1000 is likely enough for the "real dataset" view of 1 paper.
    response = supabase.table("questions") \
        .select("paper_id, question_number, part, sequence_order, is_diagram, image_path, content_description") \
        .order("created_at", desc=True) \
        .execute()
        
    rows = response.data
    if not rows:
        print("No questions found.")
        return

    outfile = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "questions_dump.csv")
    
    with open(outfile, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
        
    print(f"Successfully exported {len(rows)} records to: {outfile}")

if __name__ == "__main__":
    dump_questions()
