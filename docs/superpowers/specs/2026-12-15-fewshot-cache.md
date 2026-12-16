# P1 · Giữ phần prompt dùng chung khi ví dụ thay đổi

Phạm vi #47, #60 và #61. Khi hai câu hỏi có cùng schema, ngày UTC và ngưỡng tồn kho, thay đổi ví dụ phải giữ nguyên system prompt. Ví dụ là dữ liệu tham khảo theo lượt, xuất hiện một lần trong user payload. Cả sinh mới và sửa SQL dùng cùng tập mẫu, tuân thủ lọc cột khi sửa. Không có mẫu vẫn sinh được SQL. Giữ nguyên API, HITL, kiểm tra SQL và ngân sách.

Đo input, cached, output và thời gian theo cùng bộ câu hỏi. Đối chiếu kết quả với gold trên các truy vấn được phép. Báo riêng ảnh hưởng của việc bỏ một mẫu, ghi rõ giới hạn suy luận. Kiểm thử FE #23 với backend cô lập cho phản hồi, duyệt và tắt. Không ghi vào kho dùng chung.
