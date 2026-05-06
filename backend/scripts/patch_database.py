import os
from supabase import create_client
from dotenv import load_dotenv

# Load backend .env
_BACKEND_DIR = os.path.dirname(os.path.abspath(__file__))
load_dotenv(dotenv_path=os.path.join(_BACKEND_DIR, '..', '.env'))

def patch():
    url = os.getenv("SUPABASE_URL")
    key = os.getenv("SUPABASE_KEY") # We hope this is service role
    
    if not url or not key:
        print("Error: SUPABASE_URL or SUPABASE_KEY missing.")
        return

    supabase = create_client(url, key)
    
    print(f"Attempting to add 'marks' column to 'questions' table...")
    
    # Supabase Python client doesn't support ALTER TABLE directly.
    # We must use an RPC if defined, or if the key is service role, 
    # we might be able to trick it, but usually people add an 'exec_sql' RPC.
    
    # Try the most common 'match_questions' RPC to see if we can at least detect marks
    try:
        res = supabase.table("questions").select("*").limit(1).execute()
        if 'marks' in res.data[0]:
            print("  Column 'marks' already exists.")
            return
    except Exception as e:
        print(f"  Error checking columns: {e}")

    print("  Note: Adding columns usually requires the Supabase SQL Editor.")
    print("  Please run this in your Supabase SQL Editor:")
    print("\n  ALTER TABLE questions ADD COLUMN IF NOT EXISTS marks int DEFAULT 0;\n")
    
    # Let's try to see if there's an 'exec_sql' RPC we can use.
    # Most developers don't have this, but it's worth a shot.
    try:
        supabase.rpc("exec_sql", {"query": "ALTER TABLE questions ADD COLUMN IF NOT EXISTS marks int DEFAULT 0;"}).execute()
        print("  Successfully added 'marks' column via RPC.")
    except:
        print("  Could not add column via RPC (this is normal). Please use the SQL editor as shown above.")

if __name__ == "__main__":
    patch()
