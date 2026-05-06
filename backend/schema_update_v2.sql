-- Drop the old function signature to avoid confusion/overloading
DROP FUNCTION IF EXISTS match_questions(vector, float, int);

-- Create the new function with optional filters
create or replace function match_questions (
  query_embedding vector(3072),
  match_threshold float,
  match_count int,
  filter_year int default null,
  filter_season text default null,
  filter_paper_id text default null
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
  -- Apply optional filters if they are not null
  and (filter_year is null or papers.year = filter_year)
  and (filter_season is null or papers.season = filter_season)
  and (filter_paper_id is null or papers.id = filter_paper_id)
  order by questions.embedding <=> query_embedding
  limit match_count;
end;
$$;
