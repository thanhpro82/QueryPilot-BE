# Kế hoạch cho API execute · BE #18

1. Kiểm thử yêu cầu duyệt, sai phiên bản, quyền sở hữu và hai request cùng tranh quyền chạy.
2. Thêm cập nhật có điều kiện vào kho snapshot và triển khai endpoint thực thi theo kết quả cập nhật.
3. Dùng adapter BigQuery hiện có để kiểm tra lại, áp trần và lấy kết quả có giới hạn. Dùng GET/SSE để đọc trạng thái.
4. Chạy Ruff và pytest, ghi kết quả vào WORKLOG.md và mở PR về develop.
