import os
from dotenv import load_dotenv
import google.generativeai as genai
import PIL.Image

# Add backend to path
import sys
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

load_dotenv(dotenv_path=os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '.env'))

api_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_GENERATIVE_AI_API_KEY")
if api_key:
    genai.configure(api_key=api_key)
    os.environ["GOOGLE_API_KEY"] = api_key

def test_vision():
    # Attempt 2.0 Flash Lite (Serverless/Preview often has good quotas)
    model_name = 'models/gemini-2.0-flash-lite-001' 
    print(f"Testing Vision with {model_name}...")
    
    # Create a dummy image if none exists
    img_path = "debug_vision_test.png"
    if not os.path.exists(img_path):
        from PIL import Image, ImageDraw
        img = Image.new('RGB', (100, 30), color = (73, 109, 137))
        d = ImageDraw.Draw(img)
        d.text((10,10), "Hello World", fill=(255,255,0))
        img.save(img_path)
        print("Created dummy image.")
    
    try:
        model = genai.GenerativeModel(model_name)
        img = PIL.Image.open(img_path)
        response = model.generate_content(["What text is in this image?", img])
        print(f"Response: {response.text}")
        print("✅ Vision Working.")
    except Exception as e:
        print(f"❌ Vision Error: {e}")

if __name__ == "__main__":
    test_vision()
