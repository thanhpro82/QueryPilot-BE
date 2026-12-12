-- Review 11/12 P1: hai Admin cùng PATCH /admin/settings có thể cùng qua bước kiểm tra
-- (đọc, kiểm tra, ghi là ba thao tác rời) rồi để lại hitl_threshold_bytes > max_bytes_billed.
-- Hàm này khóa, ghép, kiểm tra và ghi trong cùng một transaction. Chạy trong Supabase SQL Editor.

create or replace function public.update_system_settings(
  p_changes jsonb,
  p_user uuid,
  p_now timestamptz
) returns jsonb
language plpgsql
security invoker
set search_path = public
as $$
declare
  merged jsonb;
begin
  -- Mọi lần cập nhật cấu hình xếp hàng sau khóa này đến hết transaction.
  perform pg_advisory_xact_lock(hashtext('public.system_settings'));

  insert into public.system_settings (key, value, updated_by, updated_at)
  select c.key, c.value, p_user, p_now
  from jsonb_each(p_changes) as c(key, value)
  on conflict (key) do update
    set value = excluded.value,
        updated_by = excluded.updated_by,
        updated_at = excluded.updated_at;

  select jsonb_object_agg(key, value) into merged
  from public.system_settings
  where key in ('hitl_threshold_bytes', 'max_bytes_billed', 'low_stock_threshold');

  if coalesce((merged ->> 'hitl_threshold_bytes')::bigint, 52428800)
     > coalesce((merged ->> 'max_bytes_billed')::bigint, 209715200) then
    -- Lỗi hủy cả transaction: phần vừa ghi ở trên không được lưu.
    raise exception 'hitl_threshold_bytes must not exceed max_bytes_billed'
      using errcode = '22023';
  end if;

  return merged;
end;
$$;

revoke all on function public.update_system_settings(jsonb, uuid, timestamptz) from public, anon, authenticated;
grant execute on function public.update_system_settings(jsonb, uuid, timestamptz) to service_role;
