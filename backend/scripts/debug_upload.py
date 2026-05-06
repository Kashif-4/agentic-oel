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

def debug_upload():
    print("--- Debugging Upload ---")
    bucket_name = "paper-images"
    filename = "debug_test.txt"
    filepath = "debug/test.txt"
    
    try:
        # 1. List Buckets
        print("1. Listing Buckets...")
        buckets = supabase.storage.list_buckets()
        bucket_names = [b.name for b in buckets]
        print(f"   Buckets found: {bucket_names}")
        
        if bucket_name not in bucket_names:
            print(f"  [Warning] Bucket '{bucket_name}' NOT found in list (likely permissions). Trying upload anyway...")
            # return

        # 2. Try Upload
        print(f"2. Uploading to '{bucket_name}/{filepath}'...")
        try:
             res = supabase.storage.from_(bucket_name).upload(
                filepath, 
                b"Debug Payload", 
                {"content-type": "text/plain", "upsert": "true"}
            )
             print(f"   Response type: {type(res)}")
             print(f"   Response: {res}")
             
             # 3. Get Public URL
             public_url = supabase.storage.from_(bucket_name).get_public_url(filepath)
             print(f"   Public URL: {public_url}")
             
        except Exception as e:
            print(f"  [Exception] Upload Exception: {e}")
            if hasattr(e, 'response'):
                 print(f"   Response Code: {e.response.status_code}")
                 print(f"   Response Text: {e.response.text}")

    except Exception as e:
        print(f"  [Exception] General Error: {e}")

if __name__ == "__main__":
    debug_upload()
