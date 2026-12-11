# Kế hoạch: nhật ký Admin có email và lọc ngày (#40)

Spec: `docs/superpowers/specs/2026-12-11-admin-logs-email-date-design.md`

1. Viết test trước:
   - API: trả `user_email`, `approved_by_email`; lọc `from`/`to`/`user_id`; 422 khi tham số sai.
   - Store: query PostgREST đúng bộ lọc; tra email qua Auth admin có cache, lỗi thì trả null.
2. `admin_store.py`: `list_logs(after, limit, filters)`, `user_emails(ids)`.
3. `admin_api.py`: đọc và kiểm tra tham số, gắn email vào từng dòng.
4. Kiểm tra với Supabase thật (chỉ đọc).
5. Cập nhật `docs/api_spec.md`, WORKLOG, commit.
