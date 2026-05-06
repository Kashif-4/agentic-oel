import os
import google.generativeai as genai
from dotenv import load_dotenv
from PIL import Image
import io

print("--- Debugging Ingestion Environment ---")

# 1. Load Env
load_dotenv(os.path.join(os.path.dirname(__file__), '..', '.env'))
api_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_GENERATIVE_AI_API_KEY")
print(f"API Key found: {'Yes (Length ' + str(len(api_key)) + ')' if api_key else 'No'}")

if not api_key:
    exit(1)

# 2. Config Gemini
genai.configure(api_key=api_key)
model = genai.GenerativeModel('models/gemini-1.5-flash')

# 3. Create dummy image (100x100 white)
img = Image.new('RGB', (100, 100), color='white')
buf = io.BytesIO()
img.save(buf, format='PNG')
img_bytes = buf.getvalue()

print("Attempting single VLM call...")
try:
    response = model.generate_content(["Describe this image in one word.", img])
    print(f"VLM Response: '{response.text.strip()}'")
    print("SUCCESS: VLM is responsive.")
except Exception as e:
    print(f"FAILURE: VLM call failed: {e}")

print("Checking Supabase Environment...")
url = os.getenv("SUPABASE_URL")
key = os.getenv("SUPABASE_KEY")
print(f"URL: {url}")
print(f"Key: {'Yes' if key else 'No'}")
