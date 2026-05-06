# PRD: Intelligent Academic Assistant (Past Paper Agent)

## Problem Statement
Traditional exam preparation is bottlenecked by the manual effort required to organize, classify, and search through decades of past papers. Existing educational platforms often lack:
1.  **Granular Question Retrieval**: Finding all 10-mark questions on "Organic Chemistry" from 2015-2023.
2.  **Visual Context Handling**: Extracting questions that rely on diagrams, graphs, or complex formatting (which standard OCR fails to capture).
3.  **Personalized Mock Generation**: Automatically building a balanced practice paper based on specific syllabus weightings.

## User Personas
### 1. The High-Achiever Student (Omar)
- **Goal**: Master specific topics where he currently performs poorly.
- **Pain Point**: Spends more time looking for relevant questions than actually solving them.
- **Success Metric**: Reduction in "search time" from hours to seconds; improvement in topic-specific scores.

### 2. The Busy Educator (Ms. Sarah)
- **Goal**: Create weekly topical tests for her class.
- **Pain Point**: Manually cutting and pasting questions from PDFs to Word documents is tedious and error-prone.
- **Success Metric**: Time taken to generate a 20-question topical quiz.

## Success Metrics
- **Extraction Accuracy**: >95% correctly parsed question sub-parts (including diagrams).
- **Retrieval Latency**: <3 seconds for complex multi-criteria queries.
- **User Engagement**: Number of custom mock exams generated per week.

## Tool & Data Inventory
### Knowledge Sources
- **Past Paper PDFs**: A repository of IGCSE/A-Level papers (Math, Physics, Chemistry).
- **Supabase PostgreSQL/PGVector**: For structured metadata and high-dimensional question embeddings.
- **Official Marking Schemes**: To ground the agent's "explanation" capabilities.

### Action Tools
- `visual_ingestion_tool`: Calls Gemini Pro Vision to extract questions + diagrams.
- `vector_query_tool`: Performs semantic and metadata-filtered searches.
- `quiz_compiler_tool`: Aggregates selected questions into a downloadable PDF format.
- `marking_scheme_lookup`: Matches retrieved questions with their official correct answers.
