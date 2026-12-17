# Biểu đồ, diễn giải tiếng Việt và chốt hỏi lại 2 vòng · BE #18

## Mục tiêu & Bối cảnh
Phục vụ ghép nối thật `QueryPilot-FE` (`NEXT_PUBLIC_API_MODE=real`) với `QueryPilot-BE` cho buổi Demo Giữa kỳ `10/12/2026` (`docs/reports/demo-plan-2026-12-10.md`), giữ nguyên 100% hợp đồng `docs/api_spec.md`.

## Phương án lựa chọn (Hybrid)
- **`chart_spec` xác định bằng Python (`result_presentation.py`):** Sinh `{type: "bar" | "line", x, y}` trực tiếp từ `(columns, rows, question, sql)`. Đảm bảo `x`, `y` luôn tồn tại trong `columns`, `y` là cột số hữu hạn, `len(rows) >= 2`, chọn `line` cho cột thời gian và `bar` cho danh mục/nguồn. Tránh rủi ro LLM bịa sai tên cột làm hỏng Recharts.
- **`insight` tiếng Việt bằng LLM (`PreviewModel.summarize`) kèm fallback Python:** Gửi câu hỏi, SQL, tên cột và tối đa 20 dòng đầu cho LLM viết 2–3 câu tiếng Việt nêu kết quả nổi bật và giả định nghiệp vụ (`QC-10`/`D-08`). Nếu LLM lỗi, timeout (15 giây) hoặc trả dữ liệu không hợp lệ, tự chuyển về `fallback_insight()` bằng Python để không làm hỏng kết quả BigQuery.
- **Lý do chọn Hybrid thay vì thuần rule hoặc thuần LLM:** Thuần rule cho câu diễn giải cứng ở kịch bản phễu chuyển đổi; thuần LLM vẫn cần lớp kiểm tra tên cột cho `chart_spec`. Hybrid cân bằng tốt giữa độ an toàn biểu đồ và chất lượng diễn giải khi demo.

## Quy tắc hỏi lại tối đa 2 vòng (đã thống nhất với BA)
- Đếm số lượt `clarification` liên tiếp ở cuối lịch sử hội thoại; đặt giới hạn cứng `MAX_CLARIFICATIONS = 2`.
- Khuôn câu trả lời 1–2 câu ngắn kèm 2–3 gợi ý phương án cụ thể; giữ cụm hỏi kỳ thời gian khi thiếu kỳ để FE hiển thị chip kỳ báo cáo.
- Khi hết 2 vòng mà vẫn mù mờ: nếu đủ căn cứ áp mặc định thì chạy tiếp và nêu giả định trong `insight`; nếu vẫn không xác định được truy vấn chính xác thì kết thúc `blocked / INVALID_REQUEST` và đưa trực tiếp kết luận 1–2 câu đã hiểu + gợi ý phương án vào `error.message`.

## Mở rộng an toàn `sql_policy` & cải tiến từ review PR #25
- Giữ nguyên allowlist 4 bảng hiện tại (`orders`, `order_items`, `products`, `events`) và toàn bộ luật chặn PII/`cost`.
- Bổ sung các toán tử/hàm chỉ đọc cần cho truy vấn phễu và tỷ lệ (`COUNTIF`, `SAFE_DIVIDE`, `IF`, `CASE`, `HAVING`, phép toán số học và so sánh trong biểu thức tổng hợp); vẫn chặn mọi literal trần kiểu `SELECT 'text'`.
- `warehouse.result_cell`: chuyển kiểu phức tạp (`list`/`dict` từ `ARRAY`/`STRUCT`) sang chuỗi JSON an toàn thay vì ném lỗi.
- `preview_store`: đọc cột `revision` từ `query_previews` và tăng động `revision + 1` trong `transition()` (ẩn `_revision` khỏi snapshot công khai).
