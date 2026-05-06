import os
import google.generativeai as genai
from dotenv import load_dotenv
from PIL import Image
import io

load_dotenv(os.path.join(os.path.dirname(__file__), '..', '.env'))
api_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_GENERATIVE_AI_API_KEY")
genai.configure(api_key=api_key)

img = Image.new('RGB', (100, 100), color='white')
buf = io.BytesIO()
img.save(buf, format='PNG')
img_bytes = buf.getvalue()

models_to_test = [
    "models/gemini-1.5-flash",
    "models/gemini-2.0-flash",
    "models/gemini-flash-latest",
    "gemini-1.5-flash"
]

for m in models_to_test:
    print(f"Testing model: {m}...")
    try:
        model = genai.GenerativeModel(m)
        response = model.generate_content(["Describe this image.", img])
        print(f"  SUCCESS: {response.text.strip()}")
        break
    except Exception as e:
        print(f"  FAILED: {e}")
