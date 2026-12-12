# #48 · Top N và diễn giải đồng hạng

Theo M11, mặc định 10 sản phẩm khi thiếu N, giữ số người dùng chỉ định và hỏi lại nếu thiếu tiêu chí. Theo D-10, chỉ nêu đồng hạng làm vượt N khi có bằng chứng trong kết quả thực thi.

Không suy ra từ số dòng toàn bảng hoặc 20 dòng mẫu. Với RANK() <= N, đếm theo đúng khóa PARTITION BY trên toàn bộ kết quả. Nếu kết quả bị cắt, thiếu khóa hoặc không nhận diện chắc chắn cấu trúc SQL, bỏ kết luận. Không thêm truy vấn, thay đổi hợp đồng API hay gửi thêm dòng cho model.
