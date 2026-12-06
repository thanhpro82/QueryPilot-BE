# Kế hoạch kiểm chứng
1. Đối chiếu PRD, issue #3/#5 và phân công. Ghi luồng hỏi lại, sửa SQL, duyệt và ghi audit trong sơ đồ.
2. So khớp từng trạng thái với API, ví dụ JSON và hành động FE. Kiểm tra lỗi hết phiên, không có quyền, duyệt lặp và vượt trần.
3. Review ngưỡng ở hai phía của từng biên, khóa hợp đồng bằng PR #3 vào develop.
4. Tách nhánh #5 từ develop đã tích hợp. Viết test cho health, xác thực, SQL validator, audit và adapter bằng client giả trước khi triển khai. Chạy ruff, pytest, Docker và CI. Dùng cấu hình môi trường cho kết nối thật.
5. Sau review #5, kiểm tra health, đăng nhập, audit và BigQuery dry-run trên develop trước khi đề nghị phát hành.
