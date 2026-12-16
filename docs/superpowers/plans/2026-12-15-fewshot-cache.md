# Kế hoạch kiểm chứng P1

1. Viết test thay mẫu, không có mẫu và sửa SQL có cột bị ẩn.
2. Tách ví dụ khỏi schema từ retrieval qua graph đến model. Đồng bộ script chạy bộ câu hỏi.
3. Kiểm tra Ruff, pytest, đo token gateway và đối chiếu kết quả BigQuery dưới ngưỡng tự chạy.
4. Chạy FE #23 với dữ liệu thử riêng. Kiểm tra vòng đời pgvector và ghi rõ các thành phần thay thế.
5. Ghi bằng chứng vào báo cáo và worklog. Giữ PR ở dạng nháp để nhóm review.
