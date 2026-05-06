-- Alter embedding to 3072 dimensions (Gemini Embedding 001 default)
-- First drop the dependent function
drop function if exists match_question_parts;

-- Alter column
alter table question_parts 
alter column embedding type vector(3072);

-- Recreate function with 3072
create or replace function match_question_parts (
  query_embedding vector(3072),
  match_threshold float,
  match_count int,
  filter_year int default null,
  filter_season text default null,
  filter_paper_id text default null
)
returns table (
  part_id uuid,
  question_id uuid,
  paper_id text,
  question_number int,
  part_label text,
  text_content text,
  image_urls text[], 
  year int,
  season text,
  similarity float
)
language plpgsql
as $$
begin
  return query
  select
    qp.id as part_id,
    q.id as question_id,
    p.id as paper_id,
    q.question_number,
    qp.part_label,
    qp.text_content,
    (
        select array_agg(qi.image_url order by qi.page_offset)
        from question_images qi
        where qi.question_id = q.id
    ) as image_urls,
    p.year,
    p.season,
    1 - (qp.embedding <=> query_embedding) as similarity
  from question_parts qp
  join questions q on qp.question_id = q.id
  join papers p on q.paper_id = p.id
  where 1 - (qp.embedding <=> query_embedding) > match_threshold
  and (filter_year is null or p.year = filter_year)
  and (filter_season is null or p.season = filter_season)
  and (filter_paper_id is null or p.id = filter_paper_id)
  order by qp.embedding <=> query_embedding
  limit match_count;
end;
$$;
