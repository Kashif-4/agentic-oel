-- Mark Schemes Table for EduQ Agent
-- Run this in Supabase SQL Editor

-- Create the mark_schemes table
CREATE TABLE IF NOT EXISTS mark_schemes (
    id              UUID DEFAULT gen_random_uuid() PRIMARY KEY,
    paper_id        TEXT NOT NULL,
    question_number INTEGER NOT NULL,
    part            TEXT,
    mark_points     JSONB,       -- array of mark point strings
    total_marks     INTEGER,
    content_text    TEXT,        -- full text of the mark scheme entry
    image_path      TEXT,        -- URL to mark scheme image in storage
    embedding       vector(3072), -- same dim as questions table
    created_at      TIMESTAMPTZ DEFAULT now()
);

-- Index for fast lookups
CREATE INDEX IF NOT EXISTS idx_ms_paper_question
    ON mark_schemes (paper_id, question_number);

-- Enable vector similarity search on mark_schemes
CREATE INDEX IF NOT EXISTS idx_ms_embedding
    ON mark_schemes USING ivfflat (embedding vector_cosine_ops)
    WITH (lists = 50);

-- RPC function for mark scheme similarity search
CREATE OR REPLACE FUNCTION match_mark_schemes(
    query_embedding vector(3072),
    match_threshold float DEFAULT 0.45,
    match_count     int     DEFAULT 5
)
RETURNS TABLE (
    id              UUID,
    paper_id        TEXT,
    question_number INTEGER,
    part            TEXT,
    mark_points     JSONB,
    total_marks     INTEGER,
    content_text    TEXT,
    image_path      TEXT,
    similarity      float
)
LANGUAGE sql STABLE AS $$
    SELECT
        id, paper_id, question_number, part,
        mark_points, total_marks, content_text, image_path,
        1 - (embedding <=> query_embedding) AS similarity
    FROM mark_schemes
    WHERE 1 - (embedding <=> query_embedding) > match_threshold
    ORDER BY embedding <=> query_embedding
    LIMIT match_count;
$$;
