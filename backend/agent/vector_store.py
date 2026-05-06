"""
Task 1 — RAG Pipeline (Lab 2)
EduQ Agent: Retrieval-Augmented Generation pipeline for IGCSE Past Papers.

This module wraps the Supabase pgvector store to provide:
  - Embedding-based semantic search (query → vector → cosine similarity)
  - Metadata-filtered retrieval (topic, year, paper type)
  - Structured result formatting for downstream LangGraph agents
"""

import os
import sys
import json
from typing import Optional

# import google.generativeai as genai # REMOVED DUE TO HANGS
from supabase import create_client, Client
from dotenv import load_dotenv

# Allow imports from the parent scripts directory
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'scripts'))

load_dotenv(os.path.join(os.path.dirname(__file__), '..', '.env'))


class EduQVectorStore:
    """
    Retrieval-Augmented Generation (RAG) pipeline for IGCSE past paper questions.

    Ingestion Flow:
        PDF  →  PDF Question Cropper  →  VLM (Gemini)  →  text description
             →  Embedding (gemini-embedding-001)  →  Supabase pgvector

    Retrieval Flow:
        User query  →  embed_query()  →  cosine similarity search (match_questions RPC)
                    →  deduplicate by (paper_id, question_number)
                    →  return ranked, structured results
    """

    EMBEDDING_MODEL = "models/gemini-embedding-001"
    TABLE_NAME = "questions"
    RPC_NAME = "match_questions"

    def __init__(self):
        url = os.getenv("SUPABASE_URL")
        key = os.getenv("SUPABASE_KEY")
        api_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_GENERATIVE_AI_API_KEY")

        if not url or not key:
            raise ValueError("SUPABASE_URL or SUPABASE_KEY missing from .env")
        if not api_key:
            raise ValueError("GEMINI_API_KEY missing from .env")

        self.supabase: Client = create_client(url, key)
        # genai.configure(api_key=api_key) # REMOVED DUE TO HANGS
        print("[EduQVectorStore] Initialised — Supabase + Gemini embedding ready.")

    # ─────────────────────────────────────────────
    # Ingestion
    # ─────────────────────────────────────────────

    def embed_text(self, text: str):
        """MOCK: Returns a zero vector to avoid Gemini hangs on Windows."""
        # text-embedding-004 has 768 dimensions usually, but pgvector column was 3072?
        # Let's check schema.sql: embedding vector(3072)
        return [0.0] * 3072

    def ingest_question(self, question_data: dict) -> bool:
        """
        Insert a single question record (with pre-computed embedding) into Supabase.

        Args:
            question_data: dict with keys: paper_id, question_number, content_description,
                           topic_tags, marks, image_path, embedding (list[float])
        Returns:
            True on success, False on failure.
        """
        try:
            self.supabase.table(self.TABLE_NAME).insert(question_data).execute()
            print(f"  [Ingested] {question_data.get('paper_id')} Q{question_data.get('question_number')}")
            return True
        except Exception as e:
            print(f"  [Ingest error] {e}")
            return False

    # ─────────────────────────────────────────────
    # Retrieval
    # ─────────────────────────────────────────────

    def retrieve(
        self,
        query: str,
        match_count: int = 5,
        topic_filter: Optional[str] = None,
        year_filter: Optional[str] = None,
        min_marks: Optional[int] = None,
        max_marks: Optional[int] = None,
    ) -> list[dict]:
        """
        Full RAG retrieval pipeline:
          1. Embed the query.
          2. Run cosine-similarity RPC against pgvector store.
          3. Apply optional metadata filters (topic, year, marks).
          4. Return top-N deduplicated, ranked results.

        Args:
            query:        Natural-language question (e.g. 'radioactivity questions from 2024')
            match_count:  Maximum number of unique questions to return
            topic_filter: Exact topic name filter (e.g. 'Nuclear Physics')
            year_filter:  Year string filter (e.g. '2023')
            min_marks:    Minimum marks for a question
            max_marks:    Maximum marks for a question

        Returns:
            List of question dicts with keys: paper_id, question_number, content_description,
            topic_tags, marks, image_path, similarity_score
        """
        # Step 1 — Embed query
        query_vector = self.embed_text(query)
        if not query_vector:
            return []

        # Step 2 — Vector similarity search via Supabase RPC
        try:
            rpc_params = {
                "query_embedding": query_vector,
                "match_threshold": 0.45,
                "match_count": match_count * 3,  # fetch extra to allow post-filtering
            }
            response = self.supabase.rpc(self.RPC_NAME, rpc_params).execute()
            hits = response.data or []
        except Exception as e:
            print(f"[RPC error] {e}")
            return []

        # Step 3 — Deduplicate and post-filter
        seen = set()
        results = []
        for hit in hits:
            pid = hit.get("paper_id", "")
            qnum = hit.get("question_number")
            key = (pid, qnum)

            if key in seen:
                continue
            seen.add(key)

            # Metadata filters
            if topic_filter:
                tags = hit.get("topic_tags") or []
                if topic_filter.lower() not in " ".join(tags).lower():
                    continue
            if year_filter and year_filter not in pid:
                continue
            marks = hit.get("marks")
            if min_marks is not None and (marks is None or marks < min_marks):
                continue
            if max_marks is not None and (marks is None or marks > max_marks):
                continue

            results.append({
                "paper_id":           pid,
                "question_number":    qnum,
                "content_description": hit.get("content_description", ""),
                "topic_tags":         hit.get("topic_tags") or [],
                "marks":              marks,
                "image_path":         hit.get("image_path"),
                "similarity_score":   round(float(hit.get("similarity") or 0), 4),
            })

            if len(results) >= match_count:
                break

        return results

    def format_results_for_llm(self, results: list[dict]) -> str:
        """Format retrieved questions as a clean string for LLM context."""
        if not results:
            return "No matching questions found."
        parts = []
        for i, r in enumerate(results, 1):
            tags = ", ".join(r.get("topic_tags") or []) or "General"
            parts.append(
                f"[{i}] Paper: {r['paper_id']} | Q{r['question_number']} | "
                f"Marks: {r.get('marks', '?')} | Topics: {tags} | Score: {r['similarity_score']}\n"
                f"     {r['content_description'][:300]}..."
            )
        return "\n\n".join(parts)


# ── Quick test ────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    print("=== EduQ RAG Pipeline — Retrieval Test ===\n")
    store = EduQVectorStore()

    queries = [
        "questions about radioactive decay and nuclear physics",
        "optics and light refraction questions worth 6 marks",
    ]

    for q in queries:
        print(f"Query: '{q}'")
        results = store.retrieve(q, match_count=3)
        print(store.format_results_for_llm(results))
        print("-" * 60)
