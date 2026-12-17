# ADR 001 · Nền tảng và quyền truy cập
Trạng thái đề nghị review cho Sprint 1.

| Quyết định | Lý do | Đánh đổi |
|---|---|---|
| FastAPI, JWT Supabase và Postgres | Dùng cùng định danh cho trạng thái hội thoại, quyền và audit | Phụ thuộc dịch vụ xác thực. Khi xác minh thất bại phải đóng quyền |
| BigQuery đọc trực tiếp TheLook | Dùng schema gốc, dry-run và trần bytes trên job | Project chạy job chịu quota. Chi phí phụ thuộc cột và phạm vi đọc |
| LangGraph và pgvector RAG (PostgREST) | Tạm dừng khi cần duyệt; ở P0 (`schema_mode="full"`) BE đọc metadata các bảng được phép trực tiếp từ `schema_metadata` qua PostgREST, và khi có cấu hình embedding thì tìm ví dụ SQL gần nghĩa trong `few_shot_examples` qua RPC `pgvector` (nhánh tìm cột theo vector chỉ chạy ở `rag_columns`/`rag_tables` khi lược đồ lớn hơn; bỏ lớp bọc LlamaIndex theo `rag_design.md` §5.1, giữ nguyên hợp đồng `ContextRetriever`/`SchemaIndexer`) | Phải lưu trạng thái theo chủ phiên, vô hiệu hóa khi SQL hoặc quyền đổi |
| LLM qua cấu hình server | Có thể đánh giá mô hình theo độ chính xác tiếng Việt và ngân sách trước khi chốt nhà cung cấp | Giới hạn một lần sửa lỗi schema, ghi token và độ trễ. Chỉ gửi metadata được phép và ví dụ đã loại dữ liệu nhạy cảm |
| sqlglot, allowlist và lọc kết quả | Chặn truy vấn vượt quyền trước dry-run và kiểm tra đầu ra trước tạo insight | Cần cập nhật allowlist khi schema thay đổi |

Mã #5 tổ chức theo src/ gồm API, xác thực, cấu hình, adapter BigQuery, audit Supabase và validator. tests/ dùng client giả. eval/ dành cho bộ đánh giá của Mai.
