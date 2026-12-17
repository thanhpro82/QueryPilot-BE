-- Kho vector cho tầng truy xuất schema và ví dụ mẫu theo docs/rag_design.md mục 2 và docs/data_model.md mục 6.2.
-- Dữ liệu nạp tại seeds/schema_metadata.json và seeds/few_shot_examples.json.
-- updated_by và created_by chưa có khóa ngoại vì bảng user_profiles chưa có migration.
create extension if not exists vector with schema extensions;

create table public.schema_metadata (
  id uuid primary key default gen_random_uuid(),
  table_name text not null,
  column_name text,
  data_type text,
  business_name_vi text not null,
  description_vi text not null,
  sample_values jsonb not null default '[]'::jsonb,
  is_allowed boolean not null default true,
  embedding extensions.vector(1536),
  updated_by uuid,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  constraint schema_metadata_table_column unique nulls not distinct (table_name, column_name),
  constraint schema_metadata_column_type check (column_name is null or data_type is not null)
);

create table public.few_shot_examples (
  id uuid primary key default gen_random_uuid(),
  question_vi text not null,
  sql_query text not null,
  tables_used text[] not null,
  difficulty text not null check (difficulty in ('easy', 'medium', 'hard')),
  source text not null default 'curated' check (source in ('curated', 'user_feedback', 'admin')),
  is_verified boolean not null default false,
  embedding extensions.vector(1536),
  created_by uuid,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create index if not exists schema_metadata_embedding_hnsw
  on public.schema_metadata using hnsw (embedding extensions.vector_cosine_ops);
create index if not exists few_shot_examples_embedding_hnsw
  on public.few_shot_examples using hnsw (embedding extensions.vector_cosine_ops);

-- Truy xuất cột theo rag_design.md mục 4 bước 2: chỉ cột được phép thuộc bảng được phép.
create function public.match_schema_columns(query_embedding extensions.vector(1536), match_count int)
returns table (
  id uuid, table_name text, column_name text, data_type text, business_name_vi text,
  description_vi text, sample_values jsonb, is_allowed boolean, score double precision
)
language sql stable security invoker
set search_path = public, extensions
as $$
  select c.id, c.table_name, c.column_name, c.data_type, c.business_name_vi,
         c.description_vi, c.sample_values, c.is_allowed, 1 - (c.embedding <=> query_embedding) as score
  from public.schema_metadata as c
  join public.schema_metadata as t
    on t.table_name = c.table_name and t.column_name is null
  where c.column_name is not null
    and c.is_allowed
    and t.is_allowed
    and c.embedding is not null
  order by c.embedding <=> query_embedding
  limit least(match_count, 50);
$$;

-- Ứng viên ví dụ mẫu đã xác thực, trả kèm embedding để Backend chọn bằng MMR.
create function public.match_few_shot_examples(query_embedding extensions.vector(1536), match_count int)
returns table (
  id uuid, question_vi text, sql_query text, tables_used text[], difficulty text,
  embedding extensions.vector(1536), score double precision
)
language sql stable security invoker
set search_path = public, extensions
as $$
  select e.id, e.question_vi, e.sql_query, e.tables_used, e.difficulty, e.embedding,
         1 - (e.embedding <=> query_embedding) as score
  from public.few_shot_examples as e
  where e.is_verified
    and e.embedding is not null
  order by e.embedding <=> query_embedding
  limit least(match_count, 50);
$$;

alter table public.schema_metadata enable row level security;
alter table public.few_shot_examples enable row level security;
revoke all on public.schema_metadata, public.few_shot_examples from anon, authenticated;
grant select, insert, update on public.schema_metadata, public.few_shot_examples to service_role;
revoke execute on function public.match_schema_columns(extensions.vector, int) from public, anon, authenticated;
revoke execute on function public.match_few_shot_examples(extensions.vector, int) from public, anon, authenticated;
grant execute on function public.match_schema_columns(extensions.vector, int) to service_role;
grant execute on function public.match_few_shot_examples(extensions.vector, int) to service_role;
