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

def check_embedding():
    model = 'models/gemini-embedding-001'
    print(f"Checking model: {model}")
    try:
        result = genai.embed_content(
            model=model,
            content="Hello world",
            task_type="retrieval_document"
        )
        emb = result['embedding']
        print(f"Dimension: {len(emb)}")
        print(f"Sample: {emb[:5]}")
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    check_embedding()
