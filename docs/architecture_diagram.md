# Kiến trúc QueryPilot
```mermaid
flowchart TB
    subgraph FE["FRONTEND  ·  HÂN"]
      UI["Giao diện · Next.js + Recharts<br/>Chat, duyệt SQL, xem kết quả"]
      CLIENT["API client · TypeScript<br/>Gửi JWT và nhận tiến trình qua SSE"]
      UI --> CLIENT
    end
    subgraph BE["BACKEND  ·  VŨ"]
      API["API · FastAPI + Pydantic<br/>Xác minh JWT và kiểm tra request"]
      SERVICE["Application Service · LangGraph<br/>Lập kế hoạch, tạm dừng và tiếp tục lượt hỏi"]
      RAG["pgvector RAG + LLM<br/>Tìm schema/ví dụ qua PostgREST và đề xuất SQL"]
      POLICY["Business Logic · sqlglot + HITL<br/>Kiểm tra quyền, SQL và ngưỡng duyệt"]
      ADAPTER["BigQuery adapter<br/>Dry-run và chạy job với trần bytes"]
      API --> SERVICE
      SERVICE --> RAG
      RAG -->|SQL đề xuất| POLICY
      SERVICE -->|Duyệt phiên bản SQL| POLICY
      POLICY --> ADAPTER
    end
    AUTH["Supabase Auth · Danh tính và JWT"]
    UI -.->|Đăng nhập| AUTH
    API -.->|Xác minh phiên| AUTH
    CLIENT -->|REST · hợp đồng FE–BE| API
    PG[("Supabase Postgres + pgvector<br/>Schema, hội thoại, checkpoint và audit")]
    BQ[("Google BigQuery<br/>Kho TheLook của nhóm")]
    RAG -.->|Tra cứu schema| PG
    SERVICE -.->|Lưu trạng thái| PG
    ADAPTER --> BQ
    classDef client fill:#eef6ff,stroke:#40668a,color:#152c42
    classDef server fill:#eef8f5,stroke:#477b6a,color:#183b30
    classDef data fill:#fff7e6,stroke:#917338,color:#433511
    class UI,CLIENT client
    class API,SERVICE,RAG,POLICY,ADAPTER server
    class PG,BQ data
    style FE fill:#fafcff,stroke:#98b2ca,color:#18324c
    style BE fill:#fbfdfc,stroke:#91b8aa,color:#204638
```

**Đọc từ trên xuống.** Hân phụ trách giao diện và client. Vũ phụ trách API, điều phối, chính sách và adapter. Mai bàn giao schema, mô tả nghiệp vụ dữ liệu và ví dụ truy vấn để nhóm tích hợp.

Supabase Auth cấp JWT khi người dùng đăng nhập. FastAPI xác minh danh tính trước khi gọi service. Trong bước lập kế hoạch, policy kiểm tra quyền trước dry-run rồi dùng số byte ước tính để chọn chạy, chờ duyệt hoặc chặn. Khi thực thi, service kiểm tra lại đúng người và phiên bản SQL. Kết quả đã lọc trở về giao diện qua API.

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

## Trạng thái của một query_id

```mermaid
stateDiagram-v2
    [*] --> analyzing : plan
    analyzing --> clarification : thiếu thông tin
    analyzing --> generating_sql : đủ ngữ cảnh
    analyzing --> failed : lỗi dịch vụ
    generating_sql --> ready : dưới 50 MiB
    generating_sql --> awaiting_approval : 50 đến hết 200 MiB
    generating_sql --> blocked : ngoài quyền hoặc vượt trần
    generating_sql --> failed : lỗi dịch vụ
    ready --> executing : execute
    awaiting_approval --> executing : duyệt đúng phiên bản
    ready --> analyzing : sửa SQL
    awaiting_approval --> analyzing : sửa SQL
    ready --> cancelled : hủy
    awaiting_approval --> cancelled : hủy
    executing --> completed : có kết quả
    executing --> failed : đã xác định lỗi
```

Clarification kết thúc lượt hiện tại. Câu trả lời làm rõ mở lượt plan mới trong cùng hội thoại. Sửa SQL tăng version. Execute lặp cùng phiên bản trả snapshot hiện hành. Mất kết nối khi đang chạy cần đối soát job_id trước khi kết luận failed.
