-- ============================================================
-- Schema Update V3: Align embedding dimensions to 768
-- (gemini-embedding-001 / text-embedding-004 output 768 dims)
-- ============================================================

-- 1. Drop old search functions
DROP FUNCTION IF EXISTS match_questions(vector, float, int);
DROP FUNCTION IF EXISTS match_questions(vector, float, int, int, text, text);
DROP FUNCTION IF EXISTS match_question_parts(vector, float, int, int, text, text);

-- 2. Migrate embedding column to 768 dimensions
-- NOTE: This clears existing embeddings. Re-run ingest.py to repopulate.
ALTER TABLE questions DROP COLUMN IF EXISTS embedding;
ALTER TABLE questions ADD COLUMN embedding vector(768);

-- 3. Recreate search function with 768 dims and all filters
CREATE OR REPLACE FUNCTION match_questions (
  query_embedding vector(768),
  match_threshold float,
  match_count int,
  filter_year int default null,
  filter_season text default null,
  filter_paper_id text default null
)
RETURNS TABLE (
  id uuid,
  paper_id text,
  question_number int,
  part text,
  year int,
  season text,
  variant int,
  subject_code text,
  image_path text,
  content_description text,
  similarity float
)
LANGUAGE plpgsql
AS $$
BEGIN
  RETURN QUERY
  SELECT
    questions.id,
    questions.paper_id,
    questions.question_number,
    questions.part,
    papers.year,
    papers.season,
    papers.variant,
    papers.subject_code,
    questions.image_path,
    questions.content_description,
    1 - (questions.embedding <=> query_embedding) AS similarity
  FROM questions
  JOIN papers ON questions.paper_id = papers.id
  WHERE questions.embedding IS NOT NULL
    AND 1 - (questions.embedding <=> query_embedding) > match_threshold
    AND (filter_year IS NULL OR papers.year = filter_year)
    AND (filter_season IS NULL OR papers.season = filter_season)
    AND (filter_paper_id IS NULL OR papers.id = filter_paper_id)
  ORDER BY questions.embedding <=> query_embedding
  LIMIT match_count;
END;
$$;
