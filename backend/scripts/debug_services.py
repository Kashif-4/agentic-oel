import os
from dotenv import load_dotenv
from supabase import create_client
import google.generativeai as genai

# Add backend to path
import sys
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

load_dotenv(dotenv_path=os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '.env'))

url = os.getenv("SUPABASE_URL")
key = os.getenv("SUPABASE_KEY")
api_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_GENERATIVE_AI_API_KEY")

print(f"Supabase Key: {key[:5]}...")
print(f"Gemini Key: {api_key[:5]}...")

supabase = create_client(url, key)
if api_key:
    genai.configure(api_key=api_key)
    os.environ["GOOGLE_API_KEY"] = api_key

def test_upload():
    print("\n--- Testing Supabase Storage ---")
    try:
        buckets = supabase.storage.list_buckets()
        print("Buckets:", [b.name for b in buckets])
        
        # Try finding 'paper-images'
        found = any(b.name == 'paper-images' for b in buckets)
        if not found:
            print("  'paper-images' bucket NOT found. Attempting to create...")
            try:
                supabase.storage.create_bucket("paper-images", {"public": True})
                print("  [OK] Bucket created.")
            except Exception as e:
                print(f"  [Error] Failed to create bucket: {e}")
        else:
            print("  [OK] 'paper-images' bucket exists.")
            
            # Try upload
            res = supabase.storage.from_("paper-images").upload("test.txt", b"Hello World", {"content-type": "text/plain", "upsert": "true"})
            print(f"Upload Result: {res}")
            
    except Exception as e:
        print(f"  [Error] Storage Error: {e}")

def test_gemini():
    print("\n--- Testing Gemini ---")
    try:
        model = genai.GenerativeModel('gemini-2.5-flash-lite-preview-09-2025')
        response = model.generate_content("Hello")
        print(f"Generate Content: {response.text}")
        
        # Test Embed
        emb = genai.embed_content(
            model='models/text-embedding-004',
            content="Hello",
            task_type="retrieval_document"
        )
        print(f"Embedding: {len(emb['embedding'])} dims")
        print("  [OK] Gemini Working.")
    except Exception as e:
        print(f"  [Error] Gemini Error: {e}")

if __name__ == "__main__":
    test_upload()
    test_gemini()
