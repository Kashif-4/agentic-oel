import os
from dotenv import load_dotenv
from supabase import create_client

load_dotenv()

url = os.getenv("SUPABASE_URL")
key = os.getenv("SUPABASE_KEY")

# Sanitize inputs (remove quotes/spaces if user pasted them)
if url: url = url.strip().strip("'").strip('"')
if key: key = key.strip().strip("'").strip('"')

if not url or not key:
    print("Error: SUPABASE_URL or SUPABASE_KEY missing in .env")
    exit(1)

print(f"Testing connection to: {url}")

try:
    # Initialize Client
    supabase = create_client(url, key)
    
    # Try a simple query (count rows in 'papers' table)
    # count='exact' allows us to ping the table even if empty
    response = supabase.table("papers").select("*", count="exact").execute()
    
    print("[OK] Connection Successful!")
    print(f"Current Paper Count: {response.count}")

    # Check Questions
    q_response = supabase.table("questions").select("*", count="exact").execute()
    print(f"Current Question Count: {q_response.count}")
    
except Exception as e:
    print("[ERROR] Connection Failed.")
    print(f"Error: {e}")
