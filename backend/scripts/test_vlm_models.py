"""
Test which VLM models are available and can process images.
"""
import os, sys, io, time
sys.stdout.reconfigure(encoding='utf-8')

from dotenv import load_dotenv
from PIL import Image
import google.generativeai as genai

# Setup
_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
_BACKEND_DIR = os.path.dirname(_SCRIPT_DIR)
load_dotenv(dotenv_path=os.path.join(_BACKEND_DIR, '.env'))

api_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_GENERATIVE_AI_API_KEY")
genai.configure(api_key=api_key)

# The model we're currently using is NOT in the list anymore:
# gemini-2.5-flash-lite-preview-06-2025 --> RETIRED
# Available alternatives from Step 1:
CANDIDATES = [
    "gemini-2.5-flash-lite",                    # latest lite alias
    "gemini-2.5-flash-lite-preview-09-2025",    # specific preview
    "gemini-2.5-flash",                         # standard flash
    "gemini-2.0-flash",                         # older flash
    "gemini-2.0-flash-lite",                    # older lite
    "gemini-3-flash-preview",                   # newest
]

# Create a tiny 50x50 test image
test_img = Image.new('RGB', (50, 50), color='white')

print("Testing each VLM model with a tiny image...")
print("=" * 60)

working = []
for model_name in CANDIDATES:
    print(f"\n  [{model_name}] Testing...", end=" ", flush=True)
    try:
        model = genai.GenerativeModel(model_name)
        response = model.generate_content([
            "Reply with just: OK",
            test_img
        ])
        txt = response.text.strip()[:30]
        print(f"[OK] Response: {txt}")
        working.append(model_name)
        time.sleep(4)
    except Exception as e:
        err = str(e)[:100]
        print(f"[FAIL] {err}")
        time.sleep(2)

print("\n" + "=" * 60)
print(f"RESULT: {len(working)} working VLM models:")
for m in working:
    print(f"  + {m}")
if not working:
    print("  (none)")
print("=" * 60)
