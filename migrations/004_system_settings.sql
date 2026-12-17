-- Tham số vận hành do Admin chỉnh qua PATCH /api/v1/admin/settings (docs/data_model.md mục 8, api_spec.md G-01).
-- updated_by chưa có khóa ngoại vì bảng user_profiles chưa có migration (cùng quy ước migration 003).
create table if not exists public.system_settings (
  key text primary key,
  value jsonb not null,
  description text,
  updated_by uuid,
  updated_at timestamptz not null default now()
);

insert into public.system_settings (key, value, description) values
  ('hitl_threshold_bytes', '52428800'::jsonb, 'Từ ngưỡng này (byte dry-run) truy vấn cần người sở hữu duyệt'),
  ('max_bytes_billed', '209715200'::jsonb, 'Trần byte quét: vượt thì chặn, đồng thời là maximum_bytes_billed của job'),
  ('low_stock_threshold', '3'::jsonb, 'Số sản phẩm tồn kho tối đa để coi là sắp hết hàng (O-03)')
on conflict (key) do nothing;

alter table public.system_settings enable row level security;
revoke all on public.system_settings from anon, authenticated;
grant select, insert, update on public.system_settings to service_role;
