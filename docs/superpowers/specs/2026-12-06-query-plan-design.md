# #18 · Một lượt hỏi tới SQL preview
JWT xác định người sở hữu. POST /query/plan tạo lượt analyzing, trả 202. GET và SSE đọc snapshot từ Supabase theo user_id. LangGraph gọi planner với ngữ cảnh hội thoại, hỏi lại tối đa một lần, lấy schema qua ContextRetriever rồi sinh SQL và gọi Warehouse.preview của #20. Chỉ dry-run. Khi retriever của Mai chưa triển khai, dùng baseline C0 với schema tĩnh của tập cột đã duyệt. Chỉ gửi câu hỏi và schema tới endpoint mô hình do nhóm cấu hình. Lỗi dịch vụ kết thúc lượt failed. Quyền kho và ngưỡng quét do validator quyết định.

## Chạy thử trên môi trường dev

1. Áp migrations `001_query_audit_events.sql` và `002_query_previews.sql` trên Supabase dev. Cấu hình Supabase, BigQuery và `LLM_BASE_URL`, `LLM_MODEL`, `LLM_API_KEY` theo `.env.example`. Model cần endpoint Chat Completions tương thích OpenAI và hỗ trợ kết quả JSON.
2. Dùng JWT của Analyst gọi POST `/api/v1/query/plan` với câu hỏi như “Đếm số đơn tháng 7/2025”. Dùng mã nhận được để gọi GET `/api/v1/query/{id}` hoặc GET `/api/v1/query/{id}/events`. Nếu Agent hỏi lại, gửi câu trả lời cùng `conversation_id`.
3. Trạng thái lưu trong Postgres. Tiến trình xử lý preview hiện chạy trong FastAPI Background Tasks. Nếu tiến trình bị dừng giữa chừng, lượt đang xử lý cần gửi lại. Checkpoint bền vững cho HITL và cơ chế khôi phục lượt đang chạy thuộc phần thực thi tiếp theo của #18.

Kiểm chứng HTTP local ngày 06/12 dùng JWT, model và lưu trạng thái giả lập, với BigQuery SDK kết nối kho thật. POST trả 202, GET trả 200 và `ready`, ước tính 36.208 byte. Lần kiểm thử chỉ dry-run.
