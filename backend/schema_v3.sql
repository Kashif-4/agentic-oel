-- Hierarchy
-- 1. Papers (Metadata) - Unchanged
create table if not exists papers (
  id text primary key, -- e.g., "0625_2023_s_4_1"
  subject_code text not null,
  year int not null,
  season text not null, -- 's', 'w', 'm'
  paper_number int not null,
  variant int not null,
  created_at timestamp with time zone default timezone('utc'::text, now()) not null
);

-- 2. Questions (The "Container")
-- Drop existing dependent tables first if they exist
drop table if exists question_parts cascade;
drop table if exists question_images cascade;
drop table if exists questions cascade;

create table questions (
    id uuid primary key default gen_random_uuid(),
    paper_id text references papers(id) on delete cascade,
    question_number int not null,
    sequence_order int, -- 1, 2, 3...
    created_at timestamp with time zone default timezone('utc'::text, now()) not null,
    unique(paper_id, question_number)
);

-- 3. Question Images (The "Visuals")
-- Stores the visual representation of the question (could be multiple if 3 pages long)
create table question_images (
    id uuid primary key default gen_random_uuid(),
    question_id uuid references questions(id) on delete cascade,
    image_url text not null,
    page_offset int default 0, -- 0 for first image, 1 for second...
    created_at timestamp with time zone default timezone('utc'::text, now()) not null
);

-- 4. Question Parts (The "Searchable Content")
-- Stores the semantic text parts: "(a)", "(b)(i)", etc.
create table question_parts (
    id uuid primary key default gen_random_uuid(),
    question_id uuid references questions(id) on delete cascade,
    part_label text, -- 'a', 'b', 'i'
    text_content text,
    embedding vector(768), -- Gemini Embedding Dimensions
    created_at timestamp with time zone default timezone('utc'::text, now()) not null
);

-- 5. Search Function
create or replace function match_question_parts (
  query_embedding vector(768),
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
  image_urls text[], -- Array of images for the parent question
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
  -- Optional Filters
  and (filter_year is null or p.year = filter_year)
  and (filter_season is null or p.season = filter_season)
  and (filter_paper_id is null or p.id = filter_paper_id)
  order by qp.embedding <=> query_embedding
  limit match_count;
end;
$$;
