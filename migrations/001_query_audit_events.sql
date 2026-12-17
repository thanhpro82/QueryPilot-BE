create table if not exists public.query_audit_events (
  id bigint generated always as identity primary key,
  created_at timestamptz not null default now(),
  query_id text not null,
  user_id uuid not null,
  status text not null,
  sql text,
  estimated_bytes bigint,
  processed_bytes bigint,
  job_id text,
  approved_by uuid,
  error_code text
);
alter table public.query_audit_events enable row level security;
revoke all on public.query_audit_events from anon, authenticated;
grant select, insert on public.query_audit_events to service_role;
