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

def cleanup():
    paper_id = "0625_s25_qp_41"
    print(f"Cleaning data for {paper_id}...")
    try:
        # Delete questions (should cascade to images and parts)
        res = supabase.table("questions").delete().eq("paper_id", paper_id).execute()
        print(f"Deleted questions: {len(res.data)}")
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    cleanup()
