-- Chạy trên PostgreSQL thử nghiệm sau 001, 002, 005, 006 và 008.
-- Mô phỏng ghi bù, HTTP timeout sau commit và worker phục hồi cùng một job.
begin;
do $$
declare
  q uuid := gen_random_uuid();
  u uuid := gen_random_uuid();
  j text := 'qp_' || q || '_v2';
  snap jsonb := jsonb_build_object('status', 'executing', 'version', 2, '_job_id', j);
  actual record;
begin
  insert into public.query_previews (query_id, user_id, conversation_id, snapshot)
    values (q, u, gen_random_uuid(), snap);
  insert into public.query_audit_events (query_id, user_id, status, job_id, estimated_bytes, approved_by)
    values (q, u, 'executing', j, 101, u),
           (q, u, 'executing', 'qp_' || q || '_v1', 999, null);
  -- Mất cả hai POST completed. SQL thô trong snapshot không được đi vào audit.
  update public.query_previews
    set snapshot = snap || '{"status":"completed","_processed_bytes":42,"sql":"RAW"}'::jsonb
    where query_id = q;
  select * into strict actual from public.query_logs where query_id = q::text;
  assert actual.status = 'completed' and actual.estimated_bytes = 101
    and actual.processed_bytes = 42 and actual.approved_by = u::text and actual.sql is null,
    'missing or incorrect completion';
  insert into public.query_audit_events (query_id, user_id, status, job_id, processed_bytes)
    values (q, u, 'completed', j, 42);
  assert (select count(*) from public.query_audit_events
          where query_id = q::text and job_id = j and status = 'completed') = 1,
    'duplicate completion after retry';

  -- Ước tính khi thực thi có thể khác preview, kể cả khi bằng 0.
  q := gen_random_uuid();
  j := 'qp_' || q || '_v1';
  insert into public.query_audit_events (query_id, user_id, status, job_id, estimated_bytes)
    values (q, u, 'executing', j, 0);
  insert into public.query_audit_events (query_id, user_id, status, job_id, estimated_bytes)
    values (q, u, 'completed', j, 999);
  assert (select estimated_bytes from public.query_logs where query_id = q::text) = 0,
    'use execution dry-run even when zero';

  -- Có ID dự kiến nhưng dry-run chặn trước khi gửi job. Giữ quyết định mới nhất.
  q := gen_random_uuid();
  j := 'qp_' || q || '_v1';
  snap := jsonb_build_object('status', 'executing', 'version', 1, '_job_id', j, 'estimated_bytes', 1);
  insert into public.query_previews (query_id, user_id, conversation_id, snapshot)
    values (q, u, gen_random_uuid(), snap);
  insert into public.query_audit_events (query_id, user_id, status, estimated_bytes)
    values (q, u, 'blocked', 262144000);
  update public.query_previews set snapshot = snap || '{"status":"blocked"}'::jsonb
    where query_id = q;
  assert (select estimated_bytes from public.query_logs where query_id = q::text) = 262144000,
    'do not overwrite a blocked dry-run with the preview estimate';
end;
$$;
rollback;
