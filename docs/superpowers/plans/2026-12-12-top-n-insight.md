# #58 · Kiểm chứng Top N

1. Tạo hai kết quả 27 dòng có cùng 20 dòng đầu, chỉ một kết quả có nhóm vượt N. Kiểm tra prompt mặc định M11.
2. Đọc cây SQL bằng sqlglot, nhận diện QUALIFY hoặc lọc hạng từ CTE/truy vấn con. Truyền bằng chứng cho bước diễn giải.
3. Kiểm tra trường hợp thiếu khóa, kết quả bị cắt, truy vấn khác và SQL không hợp lệ. Chạy pytest, Ruff và kiểm tra diff.
