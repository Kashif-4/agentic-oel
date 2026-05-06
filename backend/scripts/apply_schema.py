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

SQL_FILE = os.path.join(os.path.dirname(__file__), "../schema_v3.sql")

def apply_schema():
    print(f"Reading schema from {SQL_FILE}...")
    with open(SQL_FILE, "r") as f:
        sql = f.read()

    # Split by statement (rough but often works for simple migrations)
    # Actually, Supabase `rpc` or direct SQL is tricky without pg_net extensions enabled.
    # But wait, looking at `migrate_check.py` previously, I saw it struggled.
    
    # We will try to use the REST API to call a custom function "exec_sql" if it exists,
    # OR we assume the user has a way to run it. 
    # BUT, actually, commonly users use the SQL Editor in dashboard.
    
    # However, for this environment, I will try to use `supabase.rpc` but I don't have an `exec_sql` function.
    # It seems I cannot apply DDL (Create Table) via the JS/Python client unless there is a helper function.
    
    # Alternative: The user has `scripts/dump_data.py` working, so we have client access.
    # I will try to see if I can use `psql` command line tool if available?
    # No, 'psql' is likely not in path.
    
    # WAIT. I saw `psycopg2` failed to install.
    # I successfully installed `supabase` in `backend/venv`.
    
    # Critical fallback: I will Notify the user to run the SQL manually?
    # No, automation is better. 
    
    # I will try to use the `postgres` library if installed? No.
    
    print("WARNING: Cannot apply DDL directly via supabase-py client without an RPC function.")
    print("Please paste the content of `backend/schema_v3.sql` into the Supabase SQL Editor.")

if __name__ == "__main__":
    apply_schema()
