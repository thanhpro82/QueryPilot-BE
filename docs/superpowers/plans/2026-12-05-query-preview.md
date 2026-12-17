# Triển khai bước Validator/Dry-Run của #18

1. Viết test từ bốn mẫu SQL đã merge, ranh giới byte, quyền theo nguồn và các lỗi khi BigQuery thiếu thống kê. Chạy trên adapter cũ để xác nhận test phát hiện phần còn thiếu.
2. Tách chính sách SQL khỏi I/O. Kiểm tra từng nguồn và biểu thức trước khi tạo truy vấn BigQuery. Dùng chung kết quả phân loại cho preview và đường thực thi hiện có.
3. Chạy Ruff, pytest và bốn ca trên adapter cấu hình với warehouse của nhóm. Chỉ dry-run ba truy vấn được phép. Đối chiếu số byte và kiểm tra ca D dừng ở validator.
4. Ghi bằng chứng, tài liệu ôn Sprint 1 và worklog. Mở draft PR vào develop để Mai review, giữ #18 mở.
