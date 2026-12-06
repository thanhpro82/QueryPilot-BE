create table public.query_previews (
  query_id uuid primary key,
  user_id uuid not null,
  conversation_id uuid not null,
  created_at timestamptz not null default now(),
  revision integer not null default 1 check (revision > 0),
  snapshot jsonb not null
);
create index query_previews_conversation
  on public.query_previews (user_id, conversation_id, created_at desc, query_id desc);
alter table public.query_previews enable row level security;
revoke all on public.query_previews from anon, authenticated;
grant select, insert, update on public.query_previews to service_role;
