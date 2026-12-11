# Sửa 4 lỗi từ review core ngày 11/12/2026

## Bối cảnh
Review `develop` (`45c2a76`) nêu 2 lỗi P1 và 2 lỗi P2. Cả 4 lỗi đã được đối chiếu với code và đều có thật.

## Quyết định
1. **Lượt kẹt `executing`.** Mỗi lượt chạy ghi thêm `_executing_at` và `_approved`. Quá 150 giây mà lượt vẫn `executing` (worker dài nhất khoảng 95 giây) thì `GET /query/{id}`, SSE hoặc `POST /execute` sẽ phục hồi lượt đó:
   - Nhận lượt bằng `transition`, so khớp `_executing_at` nên chỉ một tiến trình nhận được.
   - Chạy lại worker với cùng `job_id`. Nếu BigQuery báo `Conflict` (job đã có) thì đọc lại job cũ bằng `get_job`, không chạy truy vấn lần hai.
   - Worker lưu kết quả tối đa 3 lần, chờ lùi dần giữa các lần.
2. **Cập nhật cấu hình đồng thời.** Migration 007 thêm hàm `update_system_settings`. Hàm khóa bằng `pg_advisory_xact_lock`, ghép thay đổi, kiểm tra `hitl_threshold_bytes <= max_bytes_billed` rồi ghi, tất cả trong một transaction. Kiểm tra sai thì hủy cả transaction và API trả 422 như cũ. Chưa chạy migration 007 thì dùng cách lưu cũ. `runtime_policy` hạ ngưỡng duyệt về bằng trần nếu cấu hình đã hỏng, để không lượt hỏi nào bị lỗi.
3. **Cache quyền Admin.** Đường dẫn `/api/v1/admin/*`, `/api/v1/logs` và `/revise` luôn hỏi lại Supabase Auth. Phiên bị thu hồi (401/403) thì xóa luôn cache cho các API khác.
4. **Ngưỡng tồn kho.** Prompt không còn viết cứng số 3. Bước sinh SQL nhận `low_stock_threshold` hiện hành từ `system_settings`; đọc lỗi thì dùng mặc định 3. Bộ eval vẫn chấm ở mặc định 3, nên khi chạy eval phải giữ cấu hình mặc định.

## Bổ sung sau review lần 2 (cùng ngày)
5. **Phục hồi không dry-run lại.** `Warehouse.run(recover=True)` tra job cũ bằng `get_job` trước, kiểm tra lại quyền bằng luật tĩnh (`checked_tree`) rồi đọc kết quả, không dry-run và không hỏi duyệt lại. Job chưa từng gửi (`NotFound`) thì chạy như thường. Lỗi tạm thời khi phục hồi giữ lượt ở `executing` (tối đa 3 lần phục hồi), không chốt `failed`.
6. **Nhật ký không đổi kết quả.** Ghi audit sau khi BigQuery đã chạy (`completed`, `failed`) thử 2 lần; vẫn lỗi thì ghi log lỗi để đối soát, kết quả vẫn trả cho người dùng. Audit `executing` trước khi gửi job vẫn bắt buộc.
7. **Thiếu RPC 007 thì trả 503**, không ghi theo cách cũ.
8. **ID SSE** dùng `revision` của `query_previews` (tăng ở mỗi lần lưu), đúng api_spec "id tăng dần theo query".
9. **View 006** lấy `estimated_bytes` từ sự kiện quyết định gần nhất (bỏ `planning`, `cancelled`), kể cả khi giá trị đó null. Phiên bản mới dry-run lỗi thì trả null, không mượn số của phiên bản cũ. Không cần thêm cột `version`. Migration 006 chưa chạy trên Supabase nên sửa thẳng file 006.

## Ngoài phạm vi
- Stress test toàn luồng.
