# Nhật ký hiệu năng từng lượt hỏi · 16/12/2026

Admin chọn một lượt trong Nhật ký để biết bước nào chậm và lượng token sinh văn bản và embedding ghi nhận. Dùng sự kiện query_step hiện có. Lưu danh sách có thứ tự trong snapshot._step_metrics theo query_id khi lưu trạng thái. Giữ riêng từng lần sửa SQL, giữ bước cũ qua duyệt, chạy và khôi phục. Chỉ tính các bước đã đo và lưu thành công.

GET /logs dành cho Admin đọc một nhóm snapshot mỗi trang, chỉ lấy số đo theo đúng người và lượt hỏi. Không trả nội dung prompt, phản hồi hay lỗi nội bộ. API chat và SSE không công khai trường riêng. Không đổi chính sách SQL, không phát sinh lượt LLM hay migration.

Nghiệm thu bằng lượt thành công, lỗi, sửa lặp, thiếu usage và log cũ. Token cache thuộc đầu vào. Tổng thời gian là tổng bước đo, loại thời gian chờ duyệt. Thiếu số liệu phải hiển thị rõ. Lỗi đọc số đo không làm mất nhật ký.
