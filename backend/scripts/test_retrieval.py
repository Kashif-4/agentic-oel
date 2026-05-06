import os
import sys

# Add the parent directory to sys.path so we can import from scripts
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from scripts.vector_store import VectorStore
from dotenv import load_dotenv

load_dotenv()

def test_retrieval():
    vs = VectorStore()
    
    # Query likely to exist in Physics papers (0625)
    query = input("Enter a search query (default: 'calculate the acceleration'): ") or "calculate the acceleration"
    
    print(f"\nSearching for: '{query}'...\n")
    
    results = vs.similarity_search(query, match_count=3)
    
    if not results:
        print("No results found.")
        return

    for i, res in enumerate(results):
        print(f"--- Result {i+1} (Similarity: {res.get('similarity', 0):.4f}) ---")
        print(f"Paper: {res['paper_id']} | Question: {res['question_number']}")
        print(f"Subject: {res.get('subject', 'N/A')}")
        print("-" * 20)
        print("FULL CONTEXT RETRIEVED:")
        print(res['full_text'])
        print("-" * 20)
        print(f"Images/Diagrams: {res.get('images', [])}")
        print("\n" + "="*50 + "\n")

if __name__ == "__main__":
    test_retrieval()
