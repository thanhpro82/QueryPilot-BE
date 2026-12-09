# Kế hoạch API quản trị schema, ngưỡng và nhật ký · G-01

1. Đọc `api_spec.md`, `safety_and_hitl.md`, `data_model.md` mục `schema_metadata`, `system_settings`, `query_audit_logs`; khảo sát `main.py`, `warehouse.py`, `sql_policy.py`, `rag_indexer.py` và hai PR đang mở (#32, #33) để chọn điểm sửa ít xung đột nhất. Chốt thiết kế ở file spec cùng ngày.
2. Viết migration 004 (`system_settings`, RLS chỉ service_role, nạp ba giá trị mặc định) và 005 (view `query_logs`).
3. Viết kiểm thử `tests/test_admin_api.py` trước: 401 và 403 cho cả năm endpoint, hình dạng GET, PATCH hợp lệ và mọi nhánh 404, 403, 422, ghép cấu hình, phân trang con trỏ (kể cả trùng `created_at`), lọc nhạy cảm, hình dạng request PostgREST, áp dụng ngưỡng và quyền cho `Warehouse.configured`.
4. Cài đặt `sql_policy.is_policy_permitted` và tham số `columns` của `checked_tree`; `admin_store.py`; `admin_api.py`; nối `Warehouse.configured` với `load_runtime_policy`; gắn router, mã 422 và CORS PATCH vào `main.py`.
5. Chạy `ruff check .` và `pytest -q`, ghi `WORKLOG.md`, commit. Không đẩy nhánh và không mở PR trong phạm vi này.
