# Bàn giao khung Backend #5
Từ thư mục gốc, cài Python 3.11 trở lên rồi chạy:

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python -m pip install -e ".[dev]"
Copy-Item .env.example .env
.\.venv\Scripts\python -m uvicorn querypilot.main:app --port 8000
```

GET http://localhost:8000/api/v1/healthz trả trạng thái tiến trình. Swagger tại /docs. Với Docker dùng docker compose up --build sau khi cấu hình .env.

## Kết nối dự án của nhóm
1. Điền SUPABASE_URL, SUPABASE_ANON_KEY, SUPABASE_SERVICE_ROLE_KEY trên máy chạy backend. Áp migration migrations/001_query_audit_events.sql trong Supabase SQL Editor của môi trường dev. Gán app_metadata.role bằng công cụ quản trị cho từng tài khoản Analyst/Admin, dùng giá trị analyst hoặc admin. Gọi GET /api/v1/auth/me với JWT của tài khoản đó.
2. Đặt BIGQUERY_PROJECT là project tạo job. Cấp quyền tạo job và đọc dataset được phép, dùng Google Application Default Credentials. Nếu dùng file credentials trong container, mount file read-only và đặt GOOGLE_APPLICATION_CREDENTIALS trỏ vào đường dẫn bên trong container.
3. Bộ điều phối backend khởi tạo Warehouse.configured() rồi gọi run với SQL, query_id duy nhất cho mỗi phiên bản và user_id từ token đã xác minh. Cờ approved chỉ lấy từ quyết định duyệt lưu ở server. Adapter chỉ mở một tập SQL nhỏ trên orders, order_items và products. Bộ điều phối phiên và API chạy truy vấn được triển khai ở sprint Agent.
4. So khớp các lượt ghi query_audit_events bằng query_id. Một lần thực thi có bản ghi trước và sau job. Câu SQL bị từ chối chỉ ghi mã lỗi, không ghi nội dung truy vấn.

## Kiểm thử
Chạy ruff check . và pytest -q trong virtualenv. CI dùng Python 3.11, build Docker và chạy test với Auth, PostgREST và BigQuery giả lập. Kiểm chứng live cần project Supabase, project GCP và tài khoản thử do nhóm cấu hình.

## Kiểm chứng BigQuery của nhóm
Ngày 04/12/2026, service account kết nối được dataset querypilot-data01.thelook_ecommerce_dw ở US và liệt kê đủ bảy bảng. Adapter xác thực SELECT COUNT(order_id) từ orders và gọi dry-run qua client thật, ước tính 1.000.960 byte. Giá trị phụ thuộc snapshot. Kiểm tra này không thực thi job đọc kết quả, không xác minh quyền IAM chỉ đọc và không dùng dịch vụ Supabase.
