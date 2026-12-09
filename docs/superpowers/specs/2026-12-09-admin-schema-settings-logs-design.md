# API quản trị schema, ngưỡng và nhật ký P0 · G-01

Triển khai năm endpoint theo `docs/api_spec.md` mục "Quản trị schema và ngưỡng P0 (G-01)" và "Audit và lỗi": `GET/PATCH /api/v1/admin/schema`, `GET/PATCH /api/v1/admin/settings`, `GET /api/v1/logs`. Tên trường, mã lỗi và phong bao lỗi giữ nguyên theo spec. Thiếu hoặc sai token trả 401 UNAUTHENTICATED, Analyst trả 403 ACCESS_DENIED, id không tồn tại trả 404 NOT_FOUND, body sai trả 422 INVALID_REQUEST kèm message tiếng Việt.

## Lưu trữ
- Schema dùng bảng `schema_metadata` của migration 003 (đã có dữ liệu nạp từ `seeds/schema_metadata.json`). Id API là `bảng` cho dòng bảng và `bảng.cột` cho dòng cột, cùng quy ước với `SupabaseSchemaIndexer.areindex`. `sample_values` lưu dạng `[{value, label_vi}]`, API trả mảng chuỗi `value`; khi Admin gửi mảng mới thì giữ lại `label_vi` của giá trị trùng.
- Ngưỡng dùng bảng mới `system_settings` (migration 004, theo `data_model.md` mục 8) với ba khóa `hitl_threshold_bytes` 52428800, `max_bytes_billed` 209715200, `low_stock_threshold` 3. Mặc định 3 theo O-03 trong `data_model.md`; ví dụ 10 trong `api_spec.md` chỉ là minh họa. Thiếu dòng thì dùng mặc định trong mã.
- Nhật ký dùng view mới `query_logs` (migration 005): mỗi `query_id` một dòng, gộp `query_audit_events` (trạng thái mới nhất, SQL đã loại literal, byte lớn nhất, người duyệt, job) với `query_previews` (hội thoại, câu hỏi, phiên bản). `created_at` là thời điểm sự kiện đầu tiên của lượt nên bất biến, dùng làm khóa phân trang. Cả hai bảng/view bật RLS hoặc thu hồi quyền `anon`, `authenticated`, chỉ `service_role` truy cập, giống migration 001 đến 003.
- Truy cập qua PostgREST bằng service role trong `AdminStore` (đồng bộ, `httpx`), cùng cách `PreviewStore` và `write_audit`.

## Quy tắc
- **Phân quyền:** dependency `admin_user` bọc `current_user`; chỉ `role == "admin"` qua được.
- **PATCH nhận đúng trường liệt kê** (`extra="forbid"`), kiểu chặt (không ép chuỗi sang số hay `1` sang boolean), trường có mặt không được null, phải có ít nhất một thay đổi. Lỗi pydantic đi qua handler 422 hiện có. Thêm `422 -> INVALID_REQUEST` vào bảng mã lỗi của `main.py` để lỗi nghiệp vụ 422 cũng đúng phong bao. Thêm `PATCH` vào CORS.
- **Settings:** số nguyên dương chặt, tối đa 2^53-1 (an toàn cho JavaScript). Ghép bản cập nhật vào cấu hình hiện hành rồi kiểm `hitl_threshold_bytes <= max_bytes_billed`; sai trả 422 và không ghi. Ghi nhiều khóa bằng một POST upsert nên nguyên tử. `updated_by` lấy từ JWT, `updated_at` là UTC dạng `...Z`.
- **Schema PATCH:** thứ tự kiểm tra là body (422), id tồn tại (404), chính sách (403), ghi. Một PATCH một dòng nên nguyên tử. Bật (`is_allowed=true`) một bảng hoặc cột ngoài allowlist cố định `sql_policy.PUBLIC_COLUMNS` trả 403 ACCESS_DENIED; allowlist này là nguồn duy nhất, PII và giá vốn không nằm trong đó nên tự bị chặn, thêm hàm `is_policy_permitted` dùng lại nó. Tắt thì luôn được.
- **`is_allowed` trả về là quyền hiệu lực** = cờ của dòng và cờ của bảng và allowlist server. Tắt bảng làm các cột hiện `false` mà không xóa cờ riêng của cột, bật lại bảng thì khôi phục. `updated_by` null thì `updated_at` cũng trả null dù cột DB có giá trị mặc định lúc nạp.
- **Nội dung nhạy cảm:** `redact()` che email, IPv4 và dãy từ 9 chữ số (điện thoại, thẻ, giấy tờ; ngày giờ ISO được giữ nguyên) trong `sample_values` khi lưu và khi trả, và trong `question` của nhật ký. `sql` của nhật ký đã được `audit_sql` thay literal bằng placeholder từ lúc ghi audit nên ở đây chỉ che thêm email và IPv4, không đổi số nguyên hay ngày hợp lệ. Nhật ký chỉ trả đúng 14 trường, JWT và kết quả thô không có trong nguồn dữ liệu.
- **Logs:** 50 dòng mỗi trang, mới nhất trước, sắp theo `(created_at, query_id)` giảm dần. Đọc 51 dòng để biết còn trang sau. `next_cursor` là base64url của `{"t": created_at, "q": query_id}` lấy từ dòng cuối trang, phân trang keyset `or=(created_at.lt.T,and(created_at.eq.T,query_id.lt.Q))` nên không bỏ sót khi trùng thời điểm. Con trỏ hỏng, thời gian không đọc được hoặc `query_id` ngoài `[A-Za-z0-9_-]{1,64}` trả 422. Giá trị chưa có trả null.

## Áp dụng cho plan và execute
`Warehouse.configured()` được gọi cho mỗi lượt plan và mỗi lượt execute (trong thread). Hàm này giờ gọi `load_runtime_policy()`: đọc `system_settings` và các dòng `schema_metadata` có `is_allowed=false`, tạo `Warehouse` với `approval_bytes`, `limit_bytes` (cũng là `maximum_bytes_billed` của job) và `allowed_columns` = `PUBLIC_COLUMNS` trừ bảng và cột bị tắt. `checked_tree(sql, columns=None)` nhận bản allowlist này, nên cả preview lẫn `run` kiểm lại quyền và giới hạn đang hiệu lực. Chưa cấu hình Supabase thì dùng mặc định cũ và allowlist đầy đủ (môi trường dev, test). Đã cấu hình mà đọc lỗi thì lượt plan thành `failed INTERNAL_ERROR` (đóng an toàn, không âm thầm dùng ngưỡng cũ). Không sửa `query_plan.py`.

## Tích hợp RAG
Khi sửa `business_name_vi`, `description_vi` hoặc `sample_values`, endpoint gọi `SupabaseSchemaIndexer.areindex(id)` (đã có trong `rag_indexer.py`) để nhúng lại đúng dòng, nếu có key embedding. Lỗi nhúng chỉ ghi log cảnh báo vì dữ liệu đã lưu; chạy lại `rag_indexer` để sửa. Tắt hoặc bật chỉ đổi `is_allowed`, không cần nhúng lại vì hàm `match_schema_columns` đã lọc theo cờ của cột và bảng.

## Điểm cần ghép sau khi các PR mở được gộp
- PR #32 (RAG và `sql_policy` 7 bảng): `PUBLIC_COLUMNS` mở rộng nên `is_policy_permitted` và `runtime_policy` tự theo, không cần sửa. `build_retriever` đọc thẳng `schema_metadata` nên metadata mới và `is_allowed` tới lượt plan kế tiếp; trên develop hiện tại `StaticSchemaRetriever` chưa đọc DB nên metadata chỉ có hiệu lực qua chính sách SQL. Hai PR cùng sửa `_check_scope`/`checked_tree`: nhánh này chỉ đổi chữ ký và hai chỗ tra `PUBLIC_COLUMNS` đầu hàm, cần giải xung đột thủ công nếu git báo.
- PR #33 (lịch sử, revise, hủy, phản hồi): cùng thêm router ở cuối `main.py` nên xung đột ghép dòng đơn giản. Khi `revise` tạo thêm sự kiện audit, view `query_logs` vẫn đúng vì lấy trạng thái cuối và phiên bản từ snapshot.

## Giới hạn đã biết
- `role` trong nhật ký lấy từ `app_metadata` hiện tại của tài khoản qua `auth.users`, vì chưa có cột lưu vai trò tại thời điểm truy vấn. `conversation_id`, `question`, `version` null khi không có snapshot tương ứng.
- Hai Admin PATCH settings cùng lúc có thể ghi đè nhau (đọc, ghép, ghi, không khóa lạc quan). Chấp nhận ở P0 vì chỉ Admin dùng.
- `low_stock_threshold` được lưu và trả đúng nhưng chưa có đường truy vấn tồn kho đọc nó.
- `areindex` cập nhật lại `updated_at` của dòng khi nhúng xong nên GET sau đó có thể trễ vài giây so với phản hồi PATCH.
- Migration 004, 005 chưa chạy trên Supabase thật trong phạm vi nhánh này; SQL được rà bằng mắt, chưa thực thi.
