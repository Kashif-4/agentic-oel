-- ============================================================
-- COMPLETE Schema Patch: Ensures ALL required columns exist.
-- Safe to run multiple times (uses IF NOT EXISTS).
-- Run this ONCE in Supabase SQL Editor and you're done.
-- ============================================================

-- Core columns
ALTER TABLE questions ADD COLUMN IF NOT EXISTS paper_id text REFERENCES papers(id) ON DELETE CASCADE;
ALTER TABLE questions ADD COLUMN IF NOT EXISTS question_number int;
ALTER TABLE questions ADD COLUMN IF NOT EXISTS part text;
ALTER TABLE questions ADD COLUMN IF NOT EXISTS image_path text;
ALTER TABLE questions ADD COLUMN IF NOT EXISTS content_description text;
ALTER TABLE questions ADD COLUMN IF NOT EXISTS sequence_order int;
ALTER TABLE questions ADD COLUMN IF NOT EXISTS is_diagram boolean DEFAULT false;

-- Optional columns
ALTER TABLE questions ADD COLUMN IF NOT EXISTS topic_tags text[];
ALTER TABLE questions ADD COLUMN IF NOT EXISTS difficulty text;

-- Embedding (should already exist from v3 migration, but just in case)
-- Note: Can't use IF NOT EXISTS with vector type, so we skip if it errors
DO $$
BEGIN
  IF NOT EXISTS (
    SELECT 1 FROM information_schema.columns
    WHERE table_name = 'questions' AND column_name = 'embedding'
  ) THEN
    ALTER TABLE questions ADD COLUMN embedding vector(768);
  END IF;
END $$;

-- Verify: Show all columns
SELECT column_name, data_type
FROM information_schema.columns
WHERE table_name = 'questions'
ORDER BY ordinal_position;
