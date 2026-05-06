# Project Proposal: Intelligent Academic Assistant (Past Paper Agent)

---

## 1. Product Requirements Document (PRD)

### Problem Statement
Traditional exam preparation is bottlenecked by the manual effort required to organize, classify, and search through decades of past papers. Existing educational platforms often lack:
1.  **Granular Question Retrieval**: Finding all 10-mark questions on "Organic Chemistry" from 2015-2023.
2.  **Visual Context Handling**: Extracting questions that rely on diagrams, graphs, or complex formatting (which standard OCR fails to capture).
3.  **Personalized Mock Generation**: Automatically building a balanced practice paper based on specific syllabus weightings.

### User Personas
#### 1. The High-Achiever Student (Omar)
- **Goal**: Master specific topics where he currently performs poorly.
- **Pain Point**: Spends more time looking for relevant questions than actually solving them.
- **Success Metric**: Reduction in "search time" from hours to seconds; improvement in topic-specific scores.

#### 2. The Busy Educator (Ms. Sarah)
- **Goal**: Create weekly topical tests for her class.
- **Pain Point**: Manually cutting and pasting questions from PDFs to Word documents is tedious and error-prone.
- **Success Metric**: Time taken to generate a 20-question topical quiz.

### Success Metrics
- **Extraction Accuracy**: >95% correctly parsed question sub-parts (including diagrams).
- **Retrieval Latency**: <3 seconds for complex multi-criteria queries.
- **User Engagement**: Number of custom mock exams generated per week.

### Tool & Data Inventory
#### Knowledge Sources
- **Past Paper PDFs**: A repository of IGCSE/A-Level papers (Math, Physics, Chemistry).
- **Supabase PostgreSQL/PGVector**: For structured metadata and high-dimensional question embeddings.
- **Official Marking Schemes**: To ground the agent's "explanation" capabilities.

#### Action Tools
- `visual_ingestion_tool`: Calls Gemini Pro Vision to extract questions + diagrams.
- `vector_query_tool`: Performs semantic and metadata-filtered searches.
- `quiz_compiler_tool`: Aggregates selected questions into a downloadable PDF format.
- `marking_scheme_lookup`: Matches retrieved questions with their official correct answers.

---

## 2. System Architecture

The system is built on a modular "Agentic RAG" architecture using **LangGraph** to manage multi-step reasoning and tool execution.

### Core Flow (LangGraph)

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

### Node Descriptions

#### 1. Supervisor (Router)
The brain of the operation. It uses an LLM to parse the user's natural language request and route it to the appropriate specialized node.

#### 2. Vision Extraction Node (Perceive)
This node is triggered when a user uploads a new past paper.
- **Tool**: `backend/scripts/ingest_v2.py`
- **Model**: `gemini-1.5-pro` (Vision)
- **Action**: Identifies question boundaries, sub-parts, and captures images of diagrams.

#### 3. RAG Node (Reason)
Handles complex queries like "Find all questions about momentum from 2020 onwards".
- **Tool**: `backend/scripts/vector_store.py`
- **Logic**: Performs a hybrid search (vector similarity + metadata filters).

#### 4. Compiler Node (Execute)
Takes a list of question IDs and generates a clean practice paper.
- **Tool**: `backend/scripts/quiz_generator.py` (to be implemented)
- **Output**: Returns a download link for the generated PDF.

#### 5. Answer Extraction Node
A verification step that cross-references the retrieved question with available marking schemes to ensure the provided "solution hint" is grounded in facts.

### Data Schema (Supabase)
Mapped in [schema.sql](file:///d:/PastPapers/past-paper-agent/backend/schema_v4_update.sql):
- `questions`: ID, content, metadata (year, subject, marks).
- `embeddings`: high-dimensional vectors for semantic search.
- `images`: storage paths for diagrams.
