# Kiến trúc QueryPilot
```mermaid
flowchart LR
 FE[Next.js] --> Auth[Supabase Auth]
 FE --> API[FastAPI REST và SSE]
 API --> Auth
 API --> Graph[LangGraph]
 Graph --> RAG[LlamaIndex]
 RAG --> PG[(Supabase Postgres và pgvector)]
 Graph --> Guard[sqlglot và chính sách quyền]
 Guard --> BQ[(BigQuery TheLook)]
 Graph --> PG
 API --> PG
```

## Lượt hỏi và duyệt
```mermaid
sequenceDiagram
 actor U as Người dùng
 participant F as Frontend
 participant B as FastAPI và Agent
 participant D as BigQuery
 participant A as Supabase
 U->>F: Đặt câu hỏi
 F->>B: plan và JWT
 B->>A: Xác minh user, role và phiên
 B->>B: Truy xuất schema theo quyền
 alt Chỉ số mơ hồ
 B-->>F: clarification và câu hỏi làm rõ
 else Có thể lập kế hoạch
 B->>B: Sinh SQL và kiểm tra AST
 B->>D: Dry-run
 opt Sai schema có thể sửa
 B->>B: Sửa một lần và kiểm tra lại AST
 B->>D: Dry-run lại
 end
 B->>A: Lưu phiên bản SQL và quyết định chi phí
 B-->>F: Preview hoặc lỗi chặn
 opt Cần HITL
 F-->>U: SQL và bytes
 U->>F: Xác nhận hoặc hủy
 end
 F->>B: Execute khi được phép
 B->>A: Giành quyền thực thi một lần
 B->>D: Chạy với trần bytes
 B->>B: Lọc dữ liệu đầu ra
 B->>A: Ghi trạng thái và thống kê
 B-->>F: Bảng, biểu đồ, insight
 end
```

## Audit và phục hồi
```mermaid
sequenceDiagram
 participant B as Backend
 participant A as Postgres
 participant Q as BigQuery
 B->>A: Lưu attempt và job_id trước thực thi
 B->>Q: Gửi job với job_id ổn định
 alt Mất kết nối
 B->>Q: Đối soát job_id khi phục hồi
 end
 B->>A: Cập nhật kết quả hoặc lỗi
```
Mỗi lượt thuộc một user và conversation. FE có thể đọc lại trạng thái sau mất kết nối. Nếu bước ghi nhận trước thực thi thất bại, dừng trước khi gửi job.
