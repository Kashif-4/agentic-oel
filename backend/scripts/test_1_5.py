import os
from dotenv import load_dotenv
import google.generativeai as genai

# Add backend to path
import sys
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

load_dotenv(dotenv_path=os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '.env'))

api_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_GENERATIVE_AI_API_KEY")
if api_key:
    genai.configure(api_key=api_key)
    os.environ["GOOGLE_API_KEY"] = api_key

def test_1_5():
    variants = [
        "gemini-1.5-flash",
        "models/gemini-1.5-flash",
        "gemini-1.5-flash-latest",
        "models/gemini-1.5-flash-latest",
        "gemini-1.5-flash-001",
        "gemini-1.5-flash-002"
    ]
    
    for v in variants:
        print(f"Testing {v}...")
        try:
            model = genai.GenerativeModel(v)
            resp = model.generate_content("Hello")
            print(f"  [SUCCESS]: {resp.text[:50]}...")
            break
        except Exception as e:
            print(f"  [FAILED]: {e}")

if __name__ == "__main__":
    test_1_5()
