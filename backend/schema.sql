-- Enable the pgvector extension to work with embedding vectors
create extension if not exists vector;

-- Papers Table: Stores metadata about the full PDF
create table papers (
  id text primary key, -- e.g., "0625_2023_s_4_1"
  subject_code text not null,
  year int not null,
  season text not null, -- 's', 'w', 'm'
  paper_number int not null,
  variant int not null,
  created_at timestamp with time zone default timezone('utc'::text, now()) not null
);

-- Questions Table: Stores individual cropped questions
create table questions (
  id uuid primary key default gen_random_uuid(),
  paper_id text references papers(id) on delete cascade,
  question_number int not null, -- e.g., 1, 2, 3
  part text, -- e.g., "a", "b", optional
  image_path text not null, -- Supabase Storage path: "0625/2023/s/41/q1.png"
  topic_tags text[], -- Array of strings: ["Kinematics", "Forces"]
  difficulty text, -- "Easy", "Medium", "Hard" (optional)
  
  -- The core text/description of the question for semantic search
  content_description text, 
  
  -- Ordering and Structure
  sequence_order int, -- Global order in the paper (1, 2, 3...) to reconstruct full context
  is_diagram boolean default false, -- distinct flag for visual-only chunks
  
  -- Embedding vector (Gemini 2.0 Flash is 768, Gemini Embedding 001 is 768 or 3072)
  -- 'gemini-embedding-001' outputs 3072 dimensions by default on Vertex/AI Studio
  embedding vector(3072), 

  created_at timestamp with time zone default timezone('utc'::text, now()) not null
);

-- Create a search function for RAG
drop function if exists match_questions(vector, float, int);

create or replace function match_questions (
  query_embedding vector(3072),
  match_threshold float,
  match_count int
)
returns table (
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
language plpgsql
as $$
begin
  return query
  select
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
    1 - (questions.embedding <=> query_embedding) as similarity
  from questions
  join papers on questions.paper_id = papers.id
  where 1 - (questions.embedding <=> query_embedding) > match_threshold
  order by questions.embedding <=> query_embedding
  limit match_count;
end;
$$;
