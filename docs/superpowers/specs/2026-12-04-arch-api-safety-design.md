# Thiết kế Sprint 1 của Vũ
Người dùng hỏi bằng tiếng Việt, xem SQL và số byte dự kiến đọc, nhận bảng, biểu đồ và diễn giải. Khi chỉ số mơ hồ, hệ thống hỏi lại trước khi sinh SQL. Analyst và Admin dùng cùng chính sách dữ liệu trong chat. Admin được xem audit toàn hệ thống.

Nguồn nghiệp vụ là bảy bảng TheLook trên BigQuery. Dùng kho TheLook của nhóm tại `querypilot-data01.thelook_ecommerce_dw` (US). Dataset công khai là nguồn nạp cho kho này. Supabase Auth xác minh danh tính, Postgres lưu phiên, quyền, checkpoint và audit. Số dòng và kích thước bản CSV chỉ có ý nghĩa khảo sát. Mai xác nhận danh sách cột trong data model, Hân chốt định nghĩa chỉ số.

#3 bàn giao sơ đồ, ADR, REST/SSE và chính sách truy vấn. FE phải dựng được mock cho câu hỏi mơ hồ, lỗi phân quyền, chờ duyệt và kết quả. #5 bàn giao health, auth, audit, adapter và CI. Agent hoàn chỉnh thuộc sprint kế tiếp.

Kiểm chứng bằng tài khoản hai vai trò, SQL bị sửa, yêu cầu lặp và các biên 50/200 MiB. Sau review, tích hợp qua PR vào develop. Kiểm thử trên develop trước PR phát hành vào main.
