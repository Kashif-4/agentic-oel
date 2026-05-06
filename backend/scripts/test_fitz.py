import fitz
import os
from groq import Groq
from dotenv import load_dotenv

print("--- Start Fitz Test ---")
pdf_path = os.path.join("..", "data", "0625_s24_qp_41.pdf")
print(f"Checking path: {os.path.abspath(pdf_path)}")
print(f"Exists: {os.path.exists(pdf_path)}")

if os.path.exists(pdf_path):
    doc = fitz.open(pdf_path)
    print(f"PDF Opened. Pages: {len(doc)}")
    page = doc.load_page(0)
    print("First page loaded successfully.")

print("--- Start Groq Test ---")
load_dotenv(os.path.join(os.path.dirname(__file__), '..', '.env'))
client = Groq()
print("Groq client initialized.")
# Simple non-vision call first
chat_completion = client.chat.completions.create(
    messages=[{"role": "user", "content": "Say hello"}],
    model="llama3-8b-8192",
)
print(f"Groq Response: {chat_completion.choices[0].message.content}")
