# System Architecture: Agentic Past Paper Assistant

The system is built on a modular "Agentic RAG" architecture using **LangGraph** to manage multi-step reasoning and tool execution.

## Core Flow (LangGraph)

```mermaid
graph TD
    Start((Start)) --> Supervisor{Supervisor Agent}
    
    Supervisor -->|Intent: Search| RAG[RAG Node]
    Supervisor -->|Intent: Ingest| Vision[Vision Extraction Node]
    Supervisor -->|Intent: Generate Quiz| Compiler[Compiler Node]
    
    Vision -->|Structured Data| DB[(Supabase DB)]
    RAG -->|Retrieved Context| Answer[Answer Extraction Node]
    
    Answer -->|Verify| LLM[Response Generation]
    Compiler -->|PDF Generation| FileServer[Storage]
    
    LLM --> End((End))
    FileServer --> End
```

## Node Descriptions

### 1. Supervisor (Router)
The brain of the operation. It uses an LLM to parse the user's natural language request and route it to the appropriate specialized node.

### 2. Vision Extraction Node (Perceive)
This node is triggered when a user uploads a new past paper.
- **Tool**: `backend/scripts/ingest_v2.py`
- **Model**: `gemini-1.5-pro` (Vision)
- **Action**: Identifies question boundaries, sub-parts, and captures images of diagrams.

### 3. RAG Node (Reason)
Handles complex queries like "Find all questions about momentum from 2020 onwards".
- **Tool**: `backend/scripts/vector_store.py`
- **Logic**: Performs a hybrid search (vector similarity + metadata filters).

### 4. Compiler Node (Execute)
Takes a list of question IDs and generates a clean practice paper.
- **Tool**: `backend/scripts/quiz_generator.py` (to be implemented)
- **Output**: Returns a download link for the generated PDF.

### 5. Answer Extraction Node
A verification step that cross-references the retrieved question with available marking schemes to ensure the provided "solution hint" is grounded in facts.

## Data Schema (Supabase)
Mapped in [schema.sql](file:///d:/PastPapers/past-paper-agent/backend/schema_v4_update.sql):
- `questions`: ID, content, metadata (year, subject, marks).
- `embeddings`: high-dimensional vectors for semantic search.
- `images`: storage paths for diagrams.
