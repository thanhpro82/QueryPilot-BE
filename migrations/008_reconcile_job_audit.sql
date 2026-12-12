-- Nhật ký cuối theo đúng job. Chạy sau 006, trước khi triển khai worker mới.
create index if not exists query_audit_events_job_idx
  on public.query_audit_events (query_id, job_id, id desc) where job_id is not null;

-- HTTP có thể timeout sau khi INSERT đã commit. Tuần tự hóa theo job để cả
-- worker, lần thử lại và trigger ghi bù chỉ ghi một lần cho cùng kết quả.
create or replace function public.normalize_job_audit()
returns trigger language plpgsql security invoker set search_path = pg_catalog
as $$
declare
  submitted public.query_audit_events%rowtype;
begin
  perform pg_advisory_xact_lock(hashtext(new.query_id), hashtext(new.job_id));
  if exists (
    select 1 from public.query_audit_events
    where query_id = new.query_id and job_id = new.job_id
      and user_id = new.user_id and status = new.status
  ) then
    return null;
  end if;
  select * into submitted from public.query_audit_events
    where query_id = new.query_id and job_id = new.job_id
      and user_id = new.user_id and status = 'executing'
    order by id desc limit 1;
  if found then
    -- Dry-run khi gửi mới là ước tính của job, preview có thể đã cũ.
    new.estimated_bytes := coalesce(submitted.estimated_bytes, new.estimated_bytes);
    new.approved_by := submitted.approved_by;
    new.sql := coalesce(submitted.sql, new.sql);
  end if;
  return new;
end;
$$;

drop trigger if exists normalize_job_audit on public.query_audit_events;
create trigger normalize_job_audit before insert on public.query_audit_events
  for each row when (new.job_id is not null and new.status in ('completed', 'failed', 'blocked'))
  execute function public.normalize_job_audit();

-- Ghi bù cùng transaction lưu kết quả. Chỉ dùng SQL đã che từ sự kiện executing.
create or replace function public.reconcile_job_audit()
returns trigger language plpgsql security invoker set search_path = pg_catalog
as $$
declare
  job text := new.snapshot ->> '_job_id';
  outcome text := new.snapshot ->> 'status';
begin
  -- ID được cấp trước dry-run, chỉ ghi bù khi đã có nhật ký gửi job.
  if exists (
    select 1 from public.query_audit_events
    where query_id = new.query_id::text and job_id = job
      and user_id = new.user_id and status = 'executing'
  ) and not exists (
    select 1 from public.query_audit_events
    where query_id = new.query_id::text and job_id = job
      and user_id = new.user_id and status = outcome
  ) then
    insert into public.query_audit_events
      (query_id, user_id, job_id, status, estimated_bytes, processed_bytes, error_code)
    values (
      new.query_id::text, new.user_id, job, outcome,
      (new.snapshot ->> 'estimated_bytes')::bigint,
      (new.snapshot ->> '_processed_bytes')::bigint,
      new.snapshot #>> '{error,code}'
    );
  end if;
  new.snapshot := new.snapshot - '_audit_pending';
  return new;
exception when others then
  -- Cả bảng audit có thể tạm thời không ghi được. Không làm mất kết quả.
  raise warning 'Pending audit for job % (SQLSTATE %)', job, sqlstate;
  new.snapshot := new.snapshot || '{"_audit_pending":true}'::jsonb;
  return new;
end;
$$;

drop trigger if exists reconcile_job_audit on public.query_previews;
create trigger reconcile_job_audit before update on public.query_previews
  for each row when (
    (old.snapshot ->> 'status' = 'executing' or old.snapshot ->> '_audit_pending' = 'true')
    and new.snapshot ->> 'status' in ('completed', 'failed', 'blocked')
    and new.snapshot ->> '_job_id' = old.snapshot ->> '_job_id'
  ) execute function public.reconcile_job_audit();

revoke all on function public.normalize_job_audit() from public, anon, authenticated;
revoke all on function public.reconcile_job_audit() from public, anon, authenticated;
