-- Nhật ký truy vấn cho GET /api/v1/logs (api_spec.md mục "Audit và lỗi"): mỗi query_id một dòng.
-- Gộp query_audit_events (nhiều sự kiện theo từng bước) với query_previews (hội thoại, câu hỏi, phiên bản).
-- role lấy từ app_metadata hiện tại của tài khoản vì chưa có cột lưu vai trò tại thời điểm truy vấn.
-- Chỉ service_role đọc; Backend lọc nội dung nhạy cảm của question và sql trước khi trả.
create or replace view public.query_logs as
with agg as (
  select
    e.query_id,
    min(e.created_at) as created_at,
    (array_agg(e.user_id order by e.id desc))[1] as user_id,
    (array_agg(e.status order by e.id desc))[1] as status,
    (array_agg(e.error_code order by e.id desc))[1] as error_code,
    (array_agg(e.sql order by e.id desc) filter (where e.sql is not null))[1] as sql,
    max(e.estimated_bytes) as estimated_bytes,
    max(e.processed_bytes) as processed_bytes,
    (array_agg(e.approved_by order by e.id desc) filter (where e.approved_by is not null))[1] as approved_by,
    (array_agg(e.job_id order by e.id desc) filter (where e.job_id is not null))[1] as job_id
  from public.query_audit_events as e
  group by e.query_id
)
select
  a.query_id,
  p.conversation_id::text as conversation_id,
  a.user_id::text as user_id,
  (select u.raw_app_meta_data ->> 'role' from auth.users as u where u.id = a.user_id) as role,
  p.snapshot ->> 'question' as question,
  a.sql,
  case when (p.snapshot ->> 'version') ~ '^[0-9]+$' then (p.snapshot ->> 'version')::integer end as version,
  a.estimated_bytes,
  a.processed_bytes,
  a.status,
  a.approved_by::text as approved_by,
  a.job_id,
  a.error_code,
  a.created_at
from agg as a
left join public.query_previews as p on p.query_id::text = a.query_id;

revoke all on public.query_logs from anon, authenticated;
grant select on public.query_logs to service_role;
