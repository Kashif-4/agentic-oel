"""
Task 2 — LangGraph Tools (Lab 3)
EduQ Agent: Project-specific toolset with Pydantic validation and @tool decorators.

Tools:
  1. search_past_papers   - Semantic search of the question vector store
  2. filter_by_marks      - Filter questions by mark allocation
  3. get_paper_metadata   - Fetch metadata for a specific paper
  4. get_topic_distribution - Topic breakdown of available questions
"""

import os
import sys
import json
from typing import Optional

from langchain_core.tools import tool
from pydantic import BaseModel, Field

# Allow imports from agent/ and scripts/
# Resolve paths — agent/ must come before scripts/ to avoid shadowing
_AGENT_DIR = os.path.dirname(os.path.abspath(__file__))
if _AGENT_DIR not in sys.path:
    sys.path.insert(0, _AGENT_DIR)

from dotenv import load_dotenv
load_dotenv(os.path.join(_AGENT_DIR, '..', '.env'))

# Import EduQVectorStore from THIS agent folder (not scripts/)
import importlib.util as _ilu
_spec = _ilu.spec_from_file_location("agent_vector_store", os.path.join(_AGENT_DIR, "vector_store.py"))
_mod = _ilu.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
EduQVectorStore = _mod.EduQVectorStore


# Shared store instance (lazy init)
_store: Optional[EduQVectorStore] = None

def get_store() -> EduQVectorStore:
    global _store
    if _store is None:
        _store = EduQVectorStore()
    return _store


# ─────────────────────────────────────────────────────────────────────────────
# Tool 1 — Search Past Papers
# ─────────────────────────────────────────────────────────────────────────────

class SearchPastPapersInput(BaseModel):
    query: str = Field(description="Natural-language search query, e.g. 'radioactivity questions from 2023'")
    topic_filter: Optional[str] = Field(default=None, description="Filter by topic name, e.g. 'Nuclear Physics', 'Waves'")
    year_filter: Optional[str] = Field(default=None, description="Filter by year string inside paper_id, e.g. '23', '24'")
    match_count: int = Field(default=5, ge=1, le=20, description="Maximum number of results to return")


@tool(args_schema=SearchPastPapersInput)
def search_past_papers(
    query: str,
    topic_filter: Optional[str] = None,
    year_filter: Optional[str] = None,
    match_count: int = 5,
) -> str:
    """
    Search the IGCSE past paper question bank using semantic similarity.
    Uses Gemini embeddings + Supabase pgvector cosine similarity.
    Optionally filters results by topic or year.
    Returns formatted list of matching questions with paper IDs, marks, and descriptions.
    """
    store = get_store()
    results = store.retrieve(
        query=query,
        match_count=match_count,
        topic_filter=topic_filter,
        year_filter=year_filter,
    )
    if not results:
        return "No matching questions found in the database."
    return store.format_results_for_llm(results)


# ─────────────────────────────────────────────────────────────────────────────
# Tool 2 — Filter by Marks
# ─────────────────────────────────────────────────────────────────────────────

class FilterByMarksInput(BaseModel):
    query: str = Field(description="Search query to find relevant questions")
    min_marks: int = Field(default=1, ge=1, description="Minimum mark value (inclusive)")
    max_marks: int = Field(default=10, le=20, description="Maximum mark value (inclusive)")


@tool(args_schema=FilterByMarksInput)
def filter_by_marks(query: str, min_marks: int = 1, max_marks: int = 10) -> str:
    """
    Search for past paper questions filtered by mark range.
    Useful when building an exam paper with a specific mark allocation.
    For example: 'find 6-mark questions on electricity' → min_marks=6, max_marks=6.
    Returns matching questions within the specified mark range.
    """
    store = get_store()
    results = store.retrieve(
        query=query,
        match_count=3,
        min_marks=min_marks,
        max_marks=max_marks,
    )
    if not results:
        return f"No questions found with marks between {min_marks} and {max_marks}."
    filtered = [r for r in results if min_marks <= (r.get("marks") or 0) <= max_marks]
    if not filtered:
        return f"No questions found with marks between {min_marks} and {max_marks} for that query."
    return store.format_results_for_llm(filtered)


# ─────────────────────────────────────────────────────────────────────────────
# Tool 3 — Get Paper Metadata
# ─────────────────────────────────────────────────────────────────────────────

class GetPaperMetadataInput(BaseModel):
    paper_id: str = Field(
        description="Paper ID string, e.g. '0625_m23_qp_32'. "
                    "Format: SUBJECT_SEASON+YEAR_qp_PAPERVARIANT"
    )


@tool(args_schema=GetPaperMetadataInput)
def get_paper_metadata(paper_id: str) -> str:
    """
    Retrieve structured metadata for a specific past paper by its ID.
    Decodes the paper ID into subject code, season, year, paper number, and variant.
    Also returns question count and topic distribution from the database.
    Use this to understand what a paper contains before selecting questions from it.
    """
    from supabase import create_client
    url = os.getenv("SUPABASE_URL")
    key = os.getenv("SUPABASE_KEY")
    if not url or not key:
        return "Database connection unavailable."

    supabase = create_client(url, key)

    # Decode paper ID: e.g. 0625_m23_qp_32
    parts = paper_id.split("_")
    season_map = {"m": "March", "s": "June", "w": "November"}
    season_code = parts[1][0] if len(parts) > 1 else "?"
    year_digits = parts[1][1:] if len(parts) > 1 else "?"
    paper_num = parts[3][0] if len(parts) > 3 else "?"
    variant = parts[3][1] if len(parts) > 3 and len(parts[3]) > 1 else "?"

    subject_map = {
        "0625": "Physics (IGCSE)",
        "0972": "Physics (IGCSE Int.)",
        "0620": "Chemistry (IGCSE)",
        "0610": "Biology (IGCSE)",
        "0580": "Mathematics (IGCSE)",
    }

    metadata = {
        "paper_id": paper_id,
        "subject": subject_map.get(parts[0], f"Code {parts[0]}"),
        "season": season_map.get(season_code, season_code),
        "year": f"20{year_digits}",
        "paper_number": paper_num,
        "variant": variant,
    }

    # Fetch question count and topics from DB
    try:
        resp = supabase.table("questions") \
            .select("question_number, topic_tags, marks") \
            .eq("paper_id", paper_id) \
            .execute()
        rows = resp.data or []
        # Unique questions by question_number
        seen = set()
        unique_qs = []
        for r in rows:
            if r["question_number"] not in seen:
                seen.add(r["question_number"])
                unique_qs.append(r)

        all_tags = []
        for r in unique_qs:
            all_tags.extend(r.get("topic_tags") or [])
        from collections import Counter
        topic_counts = Counter(all_tags).most_common(5)

        metadata["question_count"] = len(unique_qs)
        metadata["top_topics"] = [f"{t} ({c})" for t, c in topic_counts]
        metadata["total_marks"] = sum(r.get("marks") or 0 for r in unique_qs)
    except Exception as e:
        metadata["db_error"] = str(e)

    lines = [f"Paper Metadata — {paper_id}",
             f"  Subject:        {metadata['subject']}",
             f"  Season/Year:    {metadata['season']} {metadata['year']}",
             f"  Paper/Variant:  Paper {metadata['paper_number']} Variant {metadata['variant']}",
             f"  Questions:      {metadata.get('question_count', 'N/A')}",
             f"  Total Marks:    {metadata.get('total_marks', 'N/A')}",
             f"  Top Topics:     {', '.join(metadata.get('top_topics', []))}"]
    return "\n".join(lines)


# ─────────────────────────────────────────────────────────────────────────────
# Tool 4 — Get Topic Distribution
# ─────────────────────────────────────────────────────────────────────────────

class GetTopicDistributionInput(BaseModel):
    subject_code: str = Field(
        default="0625",
        description="Subject code to analyse. Default '0625' = Physics IGCSE."
    )
    top_n: int = Field(default=10, ge=1, le=30, description="Number of top topics to return")


@tool(args_schema=GetTopicDistributionInput)
def get_topic_distribution(subject_code: str = "0625", top_n: int = 10) -> str:
    """
    Returns the distribution of topics across all past paper questions in the database.
    Shows how many questions exist per topic so the Examiner Agent can build a balanced exam.
    Use this before assembling an exam to understand which topics are well-covered.
    """
    from supabase import create_client
    from collections import Counter

    url = os.getenv("SUPABASE_URL")
    key = os.getenv("SUPABASE_KEY")
    if not url or not key:
        return "Database connection unavailable."

    supabase = create_client(url, key)

    try:
        resp = supabase.table("questions") \
            .select("paper_id, question_number, topic_tags, marks") \
            .like("paper_id", f"{subject_code}%") \
            .execute()
        rows = resp.data or []
    except Exception as e:
        return f"Database error: {e}"

    # Deduplicate by (paper_id, question_number)
    seen = set()
    tag_counter: Counter = Counter()
    total_marks_by_topic: Counter = Counter()
    total_qs = 0

    for r in rows:
        key_q = (r["paper_id"], r["question_number"])
        if key_q in seen:
            continue
        seen.add(key_q)
        total_qs += 1
        tags = r.get("topic_tags") or ["General / Uncategorized"]
        marks = r.get("marks") or 0
        for tag in tags:
            tag_counter[tag] += 1
            total_marks_by_topic[tag] += marks

    top_topics = tag_counter.most_common(top_n)
    lines = [
        f"Topic Distribution — Subject {subject_code} ({total_qs} unique questions)\n",
        f"{'Topic':<40} {'Questions':>9} {'Total Marks':>11}",
        "-" * 62,
    ]
    for topic, count in top_topics:
        lines.append(f"{topic:<40} {count:>9} {total_marks_by_topic[topic]:>11}")

    return "\n".join(lines)




# ─────────────────────────────────────────────────────────────────────────────
# Tool 5 — Search Mark Scheme
# ─────────────────────────────────────────────────────────────────────────────

class SearchMarkSchemeInput(BaseModel):
    paper_id: str = Field(description="Paper ID, e.g. '0625_m23_qp_32'")
    question_number: int = Field(description="Question number to retrieve mark scheme for")


@tool(args_schema=SearchMarkSchemeInput)
def search_mark_scheme(paper_id: str, question_number: int) -> str:
    """
    Retrieve the official mark scheme for a specific question from the database.
    Returns the mark points (what examiners look for) and total marks available.
    Use this before grading a student's answer to know what to check against.
    """
    from supabase import create_client

    url = os.getenv("SUPABASE_URL")
    key = os.getenv("SUPABASE_KEY")
    if not url or not key:
        return "Database connection unavailable."

    supabase = create_client(url, key)

    try:
        resp = supabase.table("mark_schemes") \
            .select("*") \
            .eq("paper_id", paper_id) \
            .eq("question_number", question_number) \
            .execute()
        rows = resp.data or []
    except Exception as e:
        return f"Database error: {e}"

    if not rows:
        return (
            f"No mark scheme found for {paper_id} Q{question_number}. "
            "Mark scheme data may not yet be ingested for this paper. "
            "You can still grade using general IGCSE physics marking guidelines."
        )

    lines = [f"Mark Scheme — {paper_id} Q{question_number}"]
    total = 0
    for row in rows:
        part = row.get("part") or ""
        points = row.get("mark_points") or []
        marks = row.get("total_marks") or len(points)
        total += marks
        lines.append(f"\n  Part {part} ({marks} marks):")
        for i, pt in enumerate(points, 1):
            lines.append(f"    {i}. {pt}")

    lines.append(f"\n  Total available marks: {total}")
    return "\n".join(lines)


# ─────────────────────────────────────────────────────────────────────────────
# Tool 6 — Grade Answer (VLM-powered)
# ─────────────────────────────────────────────────────────────────────────────

class GradeAnswerInput(BaseModel):
    paper_id: str = Field(description="Paper ID of the question being answered, e.g. '0625_m23_qp_32'")
    question_number: int = Field(description="Question number being answered")
    student_answer: str = Field(
        description="The student's answer as text. For handwritten answers, "
                    "provide a base64-encoded image string prefixed with 'IMAGE:'"
    )


@tool(args_schema=GradeAnswerInput)
def grade_answer(paper_id: str, question_number: int, student_answer: str) -> str:
    """
    Grade a student's answer against the official mark scheme using AI.
    Supports both text answers and handwritten image answers (base64 encoded, prefix with 'IMAGE:').
    Returns: marks awarded, marks missed, point-by-point feedback, and total score.
    This is the high-risk tool — it reveals assessment results and should be human-approved (HITL).
    """
    import base64
    import io
    from groq import Groq

    groq_client = Groq(api_key=os.getenv("GROQ_API_KEY"))

    # Step 1: Get the mark scheme
    ms_result = search_mark_scheme.invoke({
        "paper_id": paper_id,
        "question_number": question_number
    })

    # Step 2: Prepare the student answer
    is_image = student_answer.startswith("IMAGE:")
    answer_content = []

    if is_image:
        # Handwritten answer — use VLM to read it first
        # Frontend sends: "IMAGE:data:image/jpeg;base64,..." or similar
        img_str = student_answer[6:]  # strip "IMAGE:" prefix
        
        b64_data = img_str
        if "base64," in img_str:
            b64_data = img_str.split("base64,")[1]
            
        answer_content = [
            {
                "type": "text",
                "text": (
                    f"This is a student's handwritten answer for question {question_number} "
                    f"from paper {paper_id}.\n\n"
                    f"MARK SCHEME:\n{ms_result}\n\n"
                    "Read the handwritten answer in the image carefully. "
                    "Then grade it against the mark scheme above. "
                    "For each mark point, state: AWARDED or MISSED and why. "
                    "End with: Total Marks Awarded: X / Y"
                )
            },
            {
                "type": "image_url",
                "image_url": {
                    "url": f"data:image/jpeg;base64,{b64_data}"
                }
            }
        ]
        model = "meta-llama/llama-4-scout-17b-16e-instruct"  # Groq vision model
    else:
        # Text answer
        answer_content = [
            {
                "type": "text",
                "text": (
                    f"Grade this student's answer for {paper_id} Q{question_number}.\n\n"
                    f"MARK SCHEME:\n{ms_result}\n\n"
                    f"STUDENT'S ANSWER:\n{student_answer}\n\n"
                    "For each mark point, state: AWARDED (with reason) or MISSED (with what was missing). "
                    "Be strict but fair — Cambridge IGCSE marking style. "
                    "End with a summary: Total Marks Awarded: X / Y and 1-2 lines of feedback."
                )
            }
        ]
        model = "llama-3.3-70b-versatile"

    # Step 3: Grade with Groq
    try:
        response = groq_client.chat.completions.create(
            model=model,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You are an experienced Cambridge IGCSE examiner. "
                        "Grade student answers strictly according to the mark scheme provided. "
                        "Be fair but precise — only award marks for correct physics terminology and concepts."
                    )
                },
                {"role": "user", "content": answer_content if is_image else answer_content[0]["text"]}
            ],
            temperature=0.1,
            max_tokens=1000,
        )
        return response.choices[0].message.content
    except Exception as e:
        return f"Grading failed: {e}"


# ── Export all tools ────────────────────────────────────────────────────────────
ALL_TOOLS = [
    search_past_papers,
    filter_by_marks,
    get_paper_metadata,
    get_topic_distribution,
    search_mark_scheme,
    grade_answer,
]

# Restricted tool sets for multi-agent use
EXAMINER_TOOLS = [search_past_papers, filter_by_marks, get_paper_metadata]
MARKER_TOOLS   = [search_mark_scheme, grade_answer, get_topic_distribution]

if __name__ == "__main__":
    print("=== Tool Test ===")
    print(get_topic_distribution.invoke({"subject_code": "0625", "top_n": 5}))

