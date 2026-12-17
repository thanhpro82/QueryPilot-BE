# Trung tâm tài liệu dự án — QueryPilot

- **Mã đề tài:** `DATA-01` — Hệ thống tác tử AI chuyển đổi ngôn ngữ tự nhiên sang SQL phục vụ tự khai thác dữ liệu doanh nghiệp
- **Thời gian thực hiện:** Từ ngày `03-12-2026` đến ngày `21-12-2026`, tổng cộng 18 ngày
- **Cấu trúc kho mã nguồn:**
  - Kho Backend và tài liệu trung tâm: [thanhpro82/QueryPilot-BE](https://github.com/thanhpro82/QueryPilot-BE)
  - Kho ứng dụng giao diện web: [thanhpro82/QueryPilot-FE](https://github.com/thanhpro82/QueryPilot-FE)

---

## Nguyên tắc một nguồn sự thật duy nhất

Thư mục `docs/` tại kho `QueryPilot-BE` là nơi lưu trữ tập trung toàn bộ tài liệu yêu cầu sản phẩm, phân tích nghiệp vụ và hợp đồng kỹ thuật của dự án nhằm đảm bảo tính nhất quán giữa nhánh phát triển giao diện và nhánh phát triển hệ thống phía máy chủ.

---

## Danh mục tài liệu và phân công phụ trách

### 1. Quản trị sản phẩm và quy trình làm việc nhóm — Phụ trách: Nguyễn Tuấn Thành

- **[PRD.md](PRD.md):** Trạng thái hoàn thành. Xác định bài toán nghiệp vụ, mô hình phân quyền hai vai trò `Analyst` và `Admin`, ranh giới phạm vi cơ bản `P0`, nâng cao `P1`, hạng mục loại trừ và tiêu chí nghiệm thu sản phẩm.
- **[delivery_plan.md](delivery_plan.md):** Trạng thái hoàn thành. Quy hoạch lộ trình thực hiện 18 ngày chia thành 3 Sprint, phân vai trách nhiệm và quy tắc kiểm tra chéo cho 4 thành viên.
- **[GIT_WORKFLOW.md](GIT_WORKFLOW.md):** Trạng thái hoàn thành. Quy định chiến lược tách nhánh, quy ước thông điệp commit, quy trình mở Pull Request và cơ chế tự động ghi nhận nhật ký làm việc.

### 2. Phân tích nghiệp vụ, mô hình dữ liệu, kiến trúc và kế hoạch kiểm thử

- **Bộ tài liệu phân tích nghiệp vụ gồm [user_stories.md](user_stories.md), [user_journey.md](user_journey.md), [business_glossary.md](business_glossary.md) — Phụ trách: Lê Ngọc Hân:** Trạng thái hoàn thành (cập nhật v1.3). Đặc tả danh sách câu chuyện người dùng kèm tiêu chí chấp nhận, hành trình tương tác hỏi đáp đa lượt, luồng làm rõ câu hỏi mơ hồ, xác nhận HITL và từ điển công thức tính chỉ số kinh doanh tiếng Việt.
- **[data_model.md](data_model.md) — Phụ trách: Vũ Thị Ngọc Mai:** Trạng thái hoàn thành. Chốt miền dữ liệu `TheLook E-Commerce` gồm 7 bảng với hơn 3,2 triệu bản ghi trên Google BigQuery, đặc tả sơ đồ quan hệ và chi tiết trường dữ liệu trên BigQuery cùng Supabase PostgreSQL, đi kèm kịch bản khởi tạo [scripts/bq_setup_thelook.sql](../scripts/bq_setup_thelook.sql).
- **[evaluation_plan.md](evaluation_plan.md) và [rag_design.md](rag_design.md) — Phụ trách: Vũ Thị Ngọc Mai:** Trạng thái hoàn thành. Quy định phương pháp đo độ chính xác thực thi câu lệnh SQL trên BigQuery, cấu trúc bộ câu hỏi chuẩn tiếng Việt, bộ kiểm thử an toàn và cổng HITL, cùng thiết kế tầng truy xuất trực tiếp trên `pgvector` (Supabase PostgREST RPC) cho mô tả bảng cột và ví dụ mẫu few-shot.
- **Tài liệu kiến trúc [architecture_diagram.md](architecture_diagram.md), thư mục quyết định kỹ thuật `adr/`, hợp đồng [api_spec.md](api_spec.md) và chính sách [safety_and_hitl.md](safety_and_hitl.md) — Phụ trách: Từ Hữu Minh Vũ:** Trạng thái hoàn thành (cập nhật liên tục theo các PR P0/P1). Đặc tả sơ đồ kiến trúc hệ thống bằng Mermaid, quyết định công nghệ nền tảng, hợp đồng giao tiếp giữa Frontend và Backend cùng quy tắc kiểm tra cú pháp chỉ đọc và hạn mức phê duyệt HITL.

- **[Sơ đồ kiến trúc Sprint 1 (SVG)](reports/sprint-1/po-2026-12-07/kien-truc-querypilot.svg)** trình bày kiến trúc đích, từ Workspace và xác thực đến điều phối, duyệt SQL, kho TheLook và audit.

### 3. Tài liệu thiết kế theo từng tính năng — Phụ trách: Cả nhóm

- Thư mục `docs/superpowers/specs/`: Lưu bản đặc tả thiết kế kỹ thuật ngắn trước khi cài đặt từng tính năng mới.
- Thư mục `docs/superpowers/plans/`: Lưu kế hoạch triển khai kiểm thử và lập trình theo từng bước tương ứng.

### 4. Theo dõi tiến độ và nhật ký dự án

- **[PROGRESS.md](../PROGRESS.md):** Nhật ký lịch sử commit được cập nhật tự động thông qua cơ chế Git hook sau mỗi lần commit.
- **[JOURNAL.md](../JOURNAL.md):** Nhật ký tổng kết kết quả đạt được theo từng tuần và từng mốc Sprint.
- **[WORKLOG.md](../WORKLOG.md):** Bảng ghi nhận đầu việc thực hiện hằng ngày của từng thành viên trong nhóm.
