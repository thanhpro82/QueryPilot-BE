# #47 · Rút gọn prompt

Nền so sánh develop e3bdd56. Gộp chỉ dẫn lặp trong planner và SQL, giảm số lần gửi tên trường mô tả cột. Giữ đủ dữ liệu schema, mẫu, hướng dẫn sửa SQL, công thức glossary, mốc UTC, làm rõ câu hỏi và giới hạn bảo mật. Không thay API, phân quyền, chính sách chi phí hay HITL.

So A cũ và B mới trên toàn bộ 16 ca seed golden_vi (17 lượt kể cả F01). Dùng cùng model, câu hỏi, lịch sử đầu vào và bộ ví dụ theo ca. Đo riêng input, cached, output từng bước qua usage. So kết quả với gold qua results_match, kiểm tra riêng lượt làm rõ và chờ duyệt. Ghi rõ số lần thất bại hoặc chưa chấm được. Không tăng trần tự chạy. Nếu có hồi quy, phân tích từng ca và kiểm tra lại trước khi đề nghị tích hợp.
