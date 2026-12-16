# #47 · Đo từng bước theo query_id

Cần phân biệt thời gian chờ gateway, cache prompt và bước không gọi model. Chọn log JSON INFO của Uvicorn thay cho thay đổi bảng audit hoặc hợp đồng API. Không thêm endpoint, migration, gọi model, file log cục bộ hoặc sửa prompt trong phạm vi này.

- Mỗi bước thực sự chạy ghi một sự kiện query_step, gồm query_id, step, elapsed_ms theo đồng hồ đơn điệu, số lần gọi gateway và usage do nhà cung cấp trả về. Tách planner, rag, sql_generation, estimate (gồm policy và dry-run), sql_repair từng vòng, revise, execute, recover, insight. Không tính thời gian chờ duyệt vào bước thực thi.
- Đếm cả retry HTTP trong cùng bước. Cộng số liệu đã nhận theo từng trường, ghi null nếu không có, đánh dấu thiếu khi không đủ phản hồi. cached_tokens thuộc input. Không gán 0 nếu gateway không cung cấp. Không suy ra tiền từ token.
- Tách biệt truy vấn đồng thời. Ghi nhận cả lỗi, timeout và hủy, kể cả khi có fallback. Không ghi SQL, prompt, nội dung trả lời, bản ghi dữ liệu, thông tin tài khoản, token xác thực hay nội dung ngoại lệ. Dữ liệu đo bất thường không được thay đổi kết quả.
- Kiểm tra regression của LangGraph và khả năng xem log với cấu hình chạy thật. Giữ nguyên các chốt SQL, HITL và audit hiện tại.
