# 🗄️ Hướng dẫn & Nhật ký Khởi tạo Hạ tầng Supabase (`QueryPilot`)

- **Issue liên quan:** [#24](https://github.com/thanhpro82/QueryPilot-BE/issues/24) (`[INFRA/ENV]`)
- **Phụ trách:** Nguyễn Tuấn Thành (`@thanhpro82`)
- **Ngày hoàn tất phần Supabase:** `07/12/2026`
- **Lưu ý bảo mật:** Tài liệu này **không chứa API key, mật khẩu hay connection string**. Mọi giá trị bí mật được bàn giao qua kênh nội bộ và điền vào file `.env` / `.env.local` (đã nằm trong `.gitignore`).

---

## 1. Cấu hình Supabase Project dùng chung

- **Project:** `querypilot-data01` (Supabase Free Tier, khu vực Asia-Pacific)
- **Data API & Bảo mật:** Bật Data API, tự động cấp quyền bảng mới qua Data API và bật **Row Level Security (RLS)** mặc định.
- **Extension đã bật:** `vector` (`pgvector`) sẵn sàng cho luồng RAG (`#21`).
- **Migrations đã áp dụng:**
  - `migrations/001_query_audit_events.sql` — bảng `public.query_audit_events` (RLS bật, chỉ `service_role` có quyền `SELECT, INSERT`).
  - `migrations/002_query_previews.sql` — bảng `public.query_previews` + index `query_previews_conversation` (RLS bật, chỉ `service_role` có quyền `SELECT, INSERT, UPDATE`).
- **Migrations chờ áp dụng (chạy tay trong SQL Editor, theo thứ tự):**
  - `migrations/006_query_logs_latest_bytes.sql` — view `query_logs` lấy dung lượng của phiên bản SQL mới nhất (#45).
  - `migrations/007_update_settings_atomic.sql` — hàm `update_system_settings` khóa, kiểm tra và ghi cấu hình trong một transaction (review 11/12). **Bắt buộc trước deploy:** chưa chạy thì `PATCH /admin/settings` trả 503.
  - `migrations/008_reconcile_job_audit.sql` — **chạy trước khi triển khai worker mới**. Hai trigger giữ đúng dung lượng theo job, tránh ghi trùng và ghi bù nhật ký khi lưu kết quả. Nếu bảng audit tạm thời không ghi được, snapshot vẫn giữ kết quả và đánh dấu `_audit_pending`. Lần đọc chi tiết tiếp theo thử ghi bù, không tăng revision hay gửi lại BigQuery. Migration áp dụng cho các lần ghi mới, không tự sửa dữ liệu lịch sử.

Kiểm tra trên PostgreSQL thử nghiệm bằng `tests/sql/audit_recovery.sql` sau các migration. Script dùng dữ liệu tổng hợp trong transaction và kết thúc bằng `rollback`.

---

## 2. Tài khoản kiểm thử & Phân quyền 2 vai trò (`app_metadata.role`)

Đã khởi tạo sẵn 2 tài khoản xác thực tự động (`Auto Confirm User`) trên Supabase Auth và gán vai trò trực tiếp vào `auth.users.raw_app_meta_data`:

| Email kiểm thử | Vai trò (`app_metadata.role`) | Phạm vi |
| :--- | :--- | :--- |
| `analyst@querypilot.local` | `analyst` | Hỏi đáp dữ liệu tiếng Việt, xem SQL, duyệt HITL, chỉ đọc |
| `admin@querypilot.local` | `admin` | Toàn quyền `analyst` + quản trị schema & audit log |

*(Mật khẩu kiểm thử được chia sẻ riêng trong kênh nội bộ nhóm.)*

---

## 3. Ánh xạ Biến môi trường (Supabase API Keys mới)

Project Supabase mới cấp cặp **Publishable key** (`sb_publishable_...`) và **Secret key** (`sb_secret_...`). Cả 2 key đã được kiểm chứng hoạt động tương thích trực tiếp với mã nguồn `QueryPilot-BE` hiện tại mà không cần sửa header:

| Biến môi trường | Repo sử dụng | Nguồn trên Supabase Dashboard |
| :--- | :--- | :--- |
| `SUPABASE_URL` / `NEXT_PUBLIC_SUPABASE_URL` | BE & FE | Project URL gốc dạng `https://<project-ref>.supabase.co` *(không kèm đuôi `/rest/v1`)* |
| `SUPABASE_ANON_KEY` / `NEXT_PUBLIC_SUPABASE_ANON_KEY` | BE & FE | **API Keys → Publishable key** (`sb_publishable_...`) |
| `SUPABASE_SERVICE_ROLE_KEY` | Chỉ BE | **API Keys → Secret key** (`sb_secret_...`) |
| `DATABASE_URL` | BE / RAG (`#21`) | **Connect → Session pooler URI** (tương thích IPv4) |

---

## 4. Bằng chứng kiểm chứng (`07/12/2026`)

- `GET /rest/v1/query_audit_events?limit=1` (header `apikey` + `Authorization: Bearer` dùng Secret key) → **HTTP 200**
- `GET /rest/v1/query_previews?limit=1` (header `apikey` + `Authorization: Bearer` dùng Secret key) → **HTTP 200**
- `POST /auth/v1/token?grant_type=password` + `GET /auth/v1/user`:
  - `analyst@querypilot.local` → **HTTP 200**, `app_metadata.role = "analyst"`
  - `admin@querypilot.local` → **HTTP 200**, `app_metadata.role = "admin"`

---

## 5. Cấu hình LLM & Embedding dùng chung (đã kiểm chứng)

Cả luồng Text-to-SQL (`#18`) và RAG (`#21`) dùng chung một **OpenAI API Key** (bàn giao qua kênh nội bộ, không commit vào Git):

| Biến / Tham số | Giá trị chuẩn | Mục đích & Kết quả kiểm chứng |
| :--- | :--- | :--- |
| `LLM_BASE_URL` | `https://api.openai.com/v1` | Endpoint OpenAI-compatible cho `QueryPilot-BE` |
| `LLM_MODEL` | `gpt-5.4-mini` | Sinh kế hoạch/SQL JSON mode (`POST /v1/chat/completions` → **HTTP 200**, ~2.1s) |
| Embedding model (`#21`, `#48`) | `Alibaba:Qwen3.7-Text-Embedding` qua `https://token-api.fpt.ai/v1` | Gửi kèm `dimensions = 1536`: `POST /v1/embeddings` → **HTTP 200**, đúng **1536 chiều** (khớp `R-01` & `vector(1536)`), kiểm chứng ngày 11/12/2026. Trước đó dùng `text-embedding-3-small` của OpenAI |
