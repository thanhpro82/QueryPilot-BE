# 📝 Worklog — QueryPilot (`DATA-01`)

> Nhật ký ghi nhận công việc hàng ngày của các thành viên trong nhóm (**Thành**, **Vũ**, **Hân**, **Mai**).  
> *(Lưu ý: Lịch sử từng commit chi tiết cũng được tự động ghi nhận song song tại [`PROGRESS.md`](PROGRESS.md)).*

---

## 2026-12-03 (Ngày 1 — Khởi tạo Dự án & Chuẩn bị Kick-off)

| Thành viên | Công việc thực hiện | Trạng thái | Đầu ra / Bằng chứng | Thời lượng |
| :--- | :--- | :--- | :--- | :--- |
| Nguyễn Tuấn Thành | Khởi tạo 2 repository `QueryPilot-BE` và `QueryPilot-FE` trên GitHub | ✅ Done | Repo BE & FE | 0.5h |
| Nguyễn Tuấn Thành | Biên soạn `PRD.md` v1.0 và kế hoạch 18 ngày `delivery_plan.md` (`03/12 → 21/12`) | ✅ Done | `docs/PRD.md`, `docs/delivery_plan.md` | 1.5h |
| Nguyễn Tuấn Thành | Thiết lập `GIT_WORKFLOW.md`, PR Template, quy tắc Spec-Driven (`CLAUDE.md`, `.agents/rules/`) | ✅ Done | `docs/GIT_WORKFLOW.md`, `CLAUDE.md` | 1.0h |
| Nguyễn Tuấn Thành | Tích hợp Git Hooks tự động ghi nhận commit (`PROGRESS.md`) và AI usage (`.ai-log/`) cho 2 repo | ✅ Done | `scripts/setup_hooks.ps1`, `PROGRESS.md` | 1.0h |
| Nguyễn Tuấn Thành | Tự động hóa AI chạy `setup_hooks` khi mới clone, chặn push thẳng `main`/`develop` và thêm GitHub Action kiểm tra `WORKLOG.md` trên mọi PR | ✅ Done | `.agents/rules/workflow-and-worklog.md`, `.github/workflows/pr-governance.yml` | 0.5h |
| Nguyễn Tuấn Thành | Thiết lập bảng GitHub Project `#6` nối 2 repo, gán tài khoản thành viên và đồng bộ Roadmap 3 Sprint (`03-08/12`, `09-14/12`, `15-21/12`) | ✅ Done | [Project #6](https://github.com/users/thanhpro82/projects/6), `docs/delivery_plan.md` | 0.5h |
| Nguyễn Tuấn Thành | Chốt phân công Hân (`@Nghanle05`) phụ trách chính `QueryPilot-FE` (sau khi hoàn tất BA Docs) và đồng bộ toàn bộ Issues + Project `#6` | ✅ Done | [FE #1](https://github.com/thanhpro82/QueryPilot-FE/issues/1), `docs/delivery_plan.md` | 0.2h |

**Tổng kết ngày:** Hoàn tất bộ khung quản trị dự án của PM trên cả 2 repo, sẵn sàng tổ chức họp Kick-off và bàn giao đầu việc chuyên môn cho Vũ, Hân, Mai.

---

## 2026-12-04 (Ngày 2 — Sprint 1: Bộ tài liệu Phân tích Nghiệp vụ)

| Thành viên | Công việc thực hiện | Trạng thái | Đầu ra / Bằng chứng | Thời lượng |
| :--- | :--- | :--- | :--- | :--- |
| Lê Ngọc Hân | [#2](https://github.com/thanhpro82/QueryPilot-BE/issues/2) Xây dựng `business_glossary.md`: 29 chỉ số nghiệp vụ tiếng Việt ánh xạ công thức chuẩn trên TheLook, quy ước chung, ánh xạ giá trị & kỳ thời gian, 8 quyết định BA và 4 câu hỏi mở cần chốt | 🔍 Chờ review | `docs/business_glossary.md` | 2.5h |
| Lê Ngọc Hân | [#2](https://github.com/thanhpro82/QueryPilot-BE/issues/2) Đặc tả `user_journey.md`: 3 persona, bản đồ trạng thái theo `api_spec.md`, 5 luồng chính (hỏi đáp đa lượt, hỏi lại khi mơ hồ, duyệt HITL, từ chối vượt trần/vi phạm quyền, quản trị Admin) kèm sơ đồ Mermaid và 4 khoảng trống hợp đồng API | 🔍 Chờ review | `docs/user_journey.md` | 2.0h |
| Lê Ngọc Hân | [#2](https://github.com/thanhpro82/QueryPilot-BE/issues/2) Viết `user_stories.md`: 9 Epic, 28 user story (25 P0 · 3 P1) với Acceptance Criteria Given/When/Then, 4 yêu cầu phi chức năng và ma trận truy vết PRD | 🔍 Chờ review | `docs/user_stories.md` | 2.0h |

**Tổng kết ngày (Hân):** Hoàn thành bộ 3 tài liệu BA của Issue #2, thống nhất thuật ngữ với `PRD.md`, `data_model.md`, `api_spec.md` và `safety_and_hitl.md`; nêu rõ các điểm cần Vũ/Mai/Thành chốt (giá vốn trong chỉ số lợi nhuận, nguồn bảng BigQuery, ngưỡng sắp hết hàng, endpoint quản trị schema).

## 2026-12-04 — Ngày 2: Chốt miền dữ liệu và xây dựng tài liệu đặc tả

| Thành viên | Công việc thực hiện | Trạng thái | Đầu ra và bằng chứng | Thời lượng |
| :--- | :--- | :--- | :--- | :--- |
| Vũ Thị Ngọc Mai | Khảo sát 6 bộ dữ liệu bán lẻ và thương mại điện tử, chốt chọn `TheLook E-Commerce` gồm 7 bảng với hơn 3,2 triệu dòng, khởi tạo kho `querypilot-data01.thelook_ecommerce_dw` trên BigQuery có phân vùng và gom cụm, kiểm chứng `dry_run` thực tế và hoàn thiện `docs/data_model.md` cho Issue #1 | Hoàn thành | `docs/data_model.md`, `scripts/bq_setup_thelook.sql`, `querypilot-data01.thelook_ecommerce_dw` | 2.5h |

## 2026-12-05 · Xử lý review #16

| Thành viên | Công việc | Trạng thái | Bằng chứng | Thời lượng |
|---|---|---|---|---|
| Vũ | Sửa setup BigQuery theo review của #16 và tách ca chi phí/phân quyền | Chờ review lại | Dry-run ca C 245.414.620 byte. Setup bỏ qua bảng đã tồn tại. | Chưa thống kê |
## 2026-12-04 · Backend #5

| Thành viên | Công việc | Trạng thái | Bằng chứng | Thời lượng |
|---|---|---|---|---|
| Vũ | #5 FastAPI, xác thực, audit, adapter BigQuery và CI | Chờ review | Ruff đạt, 19 test đạt, healthz qua HTTP local đạt. [Hướng dẫn](docs/reports/issue-5/README.md) | Chưa thống kê |
## 2026-12-04

| Thành viên | Công việc | Trạng thái | Đầu ra | Thời lượng |
|---|---|---|---|---|
| Vũ | #3 kiến trúc, ADR, hợp đồng REST/SSE và ngưỡng HITL | Chờ review | [API](docs/api_spec.md), [kiến trúc](docs/architecture_diagram.md), [an toàn](docs/safety_and_hitl.md) | Chưa thống kê |

## 2026-12-05 · Phản hồi review kiến trúc #3
Vũ bổ sung contract quản trị schema/settings, trường khôi phục SQL khi tải lịch sử và trạng thái quyết định Q-01 theo review của Mai trong PR #14.

## 2026-12-05 · Khởi động sớm Sprint 2

| Thành viên | Công việc | Trạng thái | Bằng chứng | Thời lượng |
|---|---|---|---|---|
| Vũ | #18 · Kiểm tra SQL và phân loại dry-run trên bốn ca TheLook của #1 | Chờ review phần validator và preview | Ruff đạt, 50 test đạt. BigQuery dry-run A 1.026.178, B 152.587.462, C 245.414.620 byte. Ca D bị chặn trước BigQuery. [Báo cáo cho PO](docs/reports/sprint-1/brief-po-2026-12-07.md) | Chưa thống kê |

## 2026-12-05 · Kế hoạch đánh giá và thiết kế RAG #4

| Thành viên | Công việc | Trạng thái | Bằng chứng | Thời lượng |
|---|---|---|---|---|
| Vũ Thị Ngọc Mai | #4 viết `docs/evaluation_plan.md` gồm phương pháp Execution Accuracy kiểu Spider, cấu trúc 50 câu hỏi tiếng Việt, 17 câu hỏi hạt giống với 16 đáp án chuẩn, 15 ca kiểm thử an toàn, 10 ca HITL và thí nghiệm so sánh 4 cấu hình; viết `docs/rag_design.md` gồm lưu trữ pgvector, luồng truy xuất LlamaIndex và hợp đồng `ContextRetriever` với #18 | Chờ review | 16 đáp án chuẩn qua kiểm tra tĩnh sqlglot: một câu SELECT/WITH, bảng đầy đủ, cột đúng `data_model.md`, không cột bị chặn, có `created_ym` khi lọc thời gian. Chưa đo `dry_run` trên BigQuery. [Kế hoạch đánh giá](docs/evaluation_plan.md), [thiết kế RAG](docs/rag_design.md) | Chưa thống kê |

## 2026-12-06 · Query plan #18

| Thành viên | Công việc | Trạng thái | Bằng chứng | Thời lượng |
|---|---|---|---|---|
| Vũ | #18 · Nối POST query plan, GET snapshot và SSE với LangGraph và bước BigQuery dry-run | Chờ review | Ruff đạt, 59 test đạt. HTTP local nhận 202 rồi ready với 36.208 byte từ BigQuery thật. [Đặc tả và cách chạy](docs/superpowers/specs/2026-12-06-query-plan-design.md) | Chưa thống kê |
| Vũ | #18 · Xử lý review PR #22 về audit trước dry-run, bảng query_previews, hợp đồng retriever và tên chế độ schema tĩnh | Đã kiểm tra cục bộ | Ruff đạt, 60 test đạt sau khi đồng bộ với develop tại `402102a`. Kiểm tra đồng bộ lại sau khi PR #20 merge. | Chưa thống kê |
---

## 2026-12-06 (Ngày 4 — Sprint 1: Xử lý review PR #17)

| Thành viên | Công việc thực hiện | Trạng thái | Đầu ra / Bằng chứng | Thời lượng |
| :--- | :--- | :--- | :--- | :--- |
| Lê Ngọc Hân | [#2](https://github.com/thanhpro82/QueryPilot-BE/issues/2) Đồng bộ `develop` vào nhánh PR #17, gỡ conflict `WORKLOG.md`/`PROGRESS.md` giữ đủ lịch sử của cả nhóm | 🔍 Chờ review | Commit merge trên `docs/ba-user-docs` | 0.5h |
| Lê Ngọc Hân | [#2](https://github.com/thanhpro82/QueryPilot-BE/issues/2) Sửa theo review của Vũ: tách ca vượt trần (Case C ≈ 234,05 MiB, `COST_LIMIT`) khỏi ca đọc IP/email (`ACCESS_DENIED` trước dry-run), cập nhật sequence Luồng 4; cập nhật trạng thái Q-01, Q-02, Q-04, Q-05, G-01 → G-04 theo quyết định PM | 🔍 Chờ review | `docs/user_journey.md`, `docs/business_glossary.md` | 1h |
| Lê Ngọc Hân | [#2](https://github.com/thanhpro82/QueryPilot-BE/issues/2) Sửa vòng 2 theo review của Vũ: đủ body `POST /query/execute` (`query_id`, `version`, `approved`) ở Luồng 1, 2, 3 và Case C, `POST /feedback` (`query_id`, `rating`); đổi ngưỡng tồn kho mặc định 10 → 3 theo O-03 (M16, D-02, Q-03, Q-04, US-23) | 🔍 Chờ review | `docs/user_journey.md` v1.2, `docs/business_glossary.md` v1.1, `docs/user_stories.md` | 0.5h |

## 2026-12-06 · Sơ đồ kiến trúc Sprint 1

Vũ bổ sung [bản SVG tổng quan](docs/reports/sprint-1/po-2026-12-07/kien-truc-querypilot.svg) để nhóm đọc luồng từ giao diện đến kho TheLook và tìm chi tiết trong tài liệu kiến trúc. Bản vẽ thể hiện kiến trúc đích.

## 2026-12-07 · Thực thi truy vấn BE #18

| Thành viên | Công việc | Trạng thái | Bằng chứng | Thời lượng |
|---|---|---|---|---|
| Vũ | #18 · Thêm API execute, khóa phiên bản đã duyệt, chống tạo job trùng và đọc kết quả qua GET/SSE | Sẵn sàng review | Ruff và 67 test đạt. Các ca kiểm tra bao gồm gửi lặp, thay đổi ngưỡng chi phí và hết hạn duyệt. Kiểm thử tích hợp với Supabase của nhóm còn chờ #24. [Đặc tả](docs/superpowers/specs/2026-12-07-query-execute-design.md) | Chưa thống kê |
---

## 2026-12-07 (Ngày 5 — Sprint 1: Khởi tạo Hạ tầng Supabase & Chuẩn hóa Board)

| Thành viên | Công việc thực hiện | Trạng thái | Đầu ra / Bằng chứng | Thời lượng |
| :--- | :--- | :--- | :--- | :--- |
| Nguyễn Tuấn Thành | Rà soát & chuẩn hóa GitHub Project `#6` (tạo Issue `#24` `[INFRA/ENV]`, thêm `[QA/UAT-P0]`, cập nhật trạng thái Sprint 1 và mô tả Draft Sprint 2–3) | ✅ Done | [Project #6](https://github.com/users/thanhpro82/projects/6), [#24](https://github.com/thanhpro82/QueryPilot-BE/issues/24) | 0.5h |
| Nguyễn Tuấn Thành | [#24](https://github.com/thanhpro82/QueryPilot-BE/issues/24) Khởi tạo Supabase Project chung (`querypilot-data01`), bật `pgvector`, chạy migration `001` & `002`, tạo 2 tài khoản `analyst`/`admin` gắn `app_metadata.role`, chốt OpenAI key (`gpt-5.4-mini` + `text-embedding-3-small` 1536 chiều) và kiểm chứng toàn bộ HTTP 200 | ✅ Done | `docs/infra_supabase_setup.md`, kiểm chứng HTTP 200 cho Auth, REST, LLM JSON & Embedding | 1.2h |

---

## 2026-12-08 (Ngày 6 — Sprint 1→2: Kế hoạch Demo Giữa kỳ 10/12)

| Thành viên | Công việc thực hiện | Trạng thái | Đầu ra / Bằng chứng | Thời lượng |
| :--- | :--- | :--- | :--- | :--- |
| Nguyễn Tuấn Thành | Lập kế hoạch Báo cáo & Demo Giữa kỳ `10/12/2026` (kịch bản 10–12 phút, phân vai 4 thành viên, lịch chuẩn bị 48 giờ và phương án dự phòng) | ✅ Done | `docs/reports/demo-plan-2026-12-10.md` | 0.5h |
| Từ Hữu Minh Vũ | [#18](https://github.com/thanhpro82/QueryPilot-BE/issues/18) Bổ sung `chart_spec` (bar/line), `insight` tiếng Việt (LLM kèm fallback), giới hạn hỏi lại tối đa 2 vòng (`MAX_CLARIFICATIONS = 2`), mở rộng `sql_policy` cho biểu thức phễu/tỷ lệ và áp 2 góp ý review PR #25 (`result_cell`, tăng `revision` động) | 🔍 Chờ review | `ruff` sạch, `80 passed` pytest. [Đặc tả](docs/superpowers/specs/2026-12-08-chart-insight-clarification-design.md) | 1.5h |
| Lê Thị Ngọc Hân | [#2](https://github.com/thanhpro82/QueryPilot-BE/issues/2) Đồng bộ tài liệu BA theo BE #18 (PR #28): hỏi lại tối đa 2 vòng, hết vòng thì chạy theo giả định mặc định hoặc `blocked` `INVALID_REQUEST` (US-05, US-06 AC4–AC5, D-07); lời diễn giải 2–3 câu kèm bản dự phòng (US-09 AC4, QC-10, D-08); quy tắc biểu đồ bar/line, không vẽ khi < 2 dòng hoặc không có cột số (US-08); thống nhất câu `cancelled` với FE; Case B ≈ 139 MiB; sửa điểm lệch cũ (Q-05 và trạng thái §6, G-01, US-15 AC2, US-22 AC1, US-24 AC1) | 🔍 Chờ review | [PR #29](https://github.com/thanhpro82/QueryPilot-BE/pull/29): `docs/user_journey.md` v1.3, `docs/user_stories.md` v1.1, `docs/business_glossary.md` v1.2 | 1h |
| Vũ Thị Ngọc Mai | [#21](https://github.com/thanhpro82/QueryPilot-BE/issues/21) Viết migration `003` cho `pgvector`, nạp schema 85 dòng có giá trị mẫu đo trên BigQuery và 28 ví dụ few-shot đã chạy thật, cài đặt tầng truy xuất cho 4 chế độ schema kèm test RAG-C01 đến C06 | 🟡 In Progress | `migrations/003_rag_vector_store.sql`, `seeds/`, `src/querypilot/rag_retriever.py`, chờ chạy migration trên Supabase | 4h |

---

## 2026-12-09 (Ngày 7 — Sprint 2: Kiểm chứng giá trị RAG)

| Thành viên | Công việc thực hiện | Trạng thái | Đầu ra / Bằng chứng | Thời lượng |
| :--- | :--- | :--- | :--- | :--- |
| Vũ Thị Ngọc Mai | [#21](https://github.com/thanhpro82/QueryPilot-BE/issues/21) Mở rộng bộ đánh giá lên 51 câu, viết bộ chấm EX và độ đo truy xuất, chạy thí nghiệm 6 cấu hình RAG và không RAG. Lần chạy 1: đưa toàn bộ schema kèm 3 ví dụ mẫu đạt EX 80,4% so với 60,8% không RAG, Schema RAG theo cột giảm còn 29,4% | 🟡 In Progress | `docs/reports/issue-21/rag-ablation.md`, `eval/results/ablation-gemini-3.5-flash-lite/`, lần 2 và 3 chạy tiếp khi có hạn mức | 4h |
| Vũ Thị Ngọc Mai | [#21](https://github.com/thanhpro82/QueryPilot-BE/issues/21) Hoàn tất đủ 3 lần chạy, 918 lượt: kết luận giữ nguyên với kiểm định McNemar. Viết script nạp dữ liệu vector vào Supabase và cài đặt `SchemaIndexer.areindex` kèm 7 test | 🟡 In Progress | `src/querypilot/rag_indexer.py`, `tests/test_rag_indexer.py`, `summary-run3.md`. Chạy thử `--dry-run` đủ embedding trong tệp đệm. Chờ chạy migration 003 trên Supabase để nạp thật | 3h |
| Vũ Thị Ngọc Mai | [#21](https://github.com/thanhpro82/QueryPilot-BE/issues/21) Đính chính thí nghiệm: tách 112 lượt API từ chối vì key không hợp lệ đã bị tính nhầm là câu sai, chạy lại bằng key hợp lệ, sửa bộ chạy để dừng khi API từ chối. Thêm phân tích chi phí và giá trị vào báo cáo. `areindex` nhận id dạng `orders.status` theo `api_spec.md`. Cập nhật tài liệu theo quyết định không dùng LlamaIndex | 🟡 In Progress | `docs/reports/issue-21/rag-ablation.md` mục 5.4, `excluded-provider-errors.jsonl`, 243 test qua. Kết luận chính không đổi | 2h |
| Vũ Thị Ngọc Mai | [#21](https://github.com/thanhpro82/QueryPilot-BE/issues/21) Nạp dữ liệu thật vào Supabase sau migration 003: 85 dòng schema, 28 ví dụ mẫu. Kiểm chứng số dòng, chạy lại không trùng, truy xuất qua `SupabaseRagStore` cho top 10 cột trùng kho trong bộ nhớ | 🟡 In Progress | Lệnh `python -m querypilot.rag_indexer`. Ví dụ mẫu chờ BA đặt `is_verified` | 0.5h |
| Từ Hữu Minh Vũ | G-01 API quản trị P0: `GET/PATCH /admin/schema`, `GET/PATCH /admin/settings`, `GET /logs` kèm migration 004 `system_settings`, 005 view `query_logs`. Ngưỡng HITL, trần quét và quyền bảng, cột do Admin chỉnh được áp cho lượt plan và execute kế tiếp qua `Warehouse.configured` | 🟡 In Progress | `src/querypilot/admin_api.py`, `admin_store.py`, `tests/test_admin_api.py`, spec và plan `2026-12-09-admin-schema-settings-logs`. 323 test qua, ruff sạch. Migration chưa chạy trên Supabase thật | 4h |
| Từ Hữu Minh Vũ | [#18](https://github.com/thanhpro82/QueryPilot-BE/issues/18) Hoàn thiện 5 API cho màn `/chat` (`GET /conversations`, `GET /conversations/{id}`, `POST /query/{id}/revise`, `POST /query/{id}/cancel`, `POST /feedback`) và truyền thêm `insight` lượt trước vào ngữ cảnh Planner (`US-04`, `US-28`) | 🔍 Chờ review | `ruff` sạch, `248 passed` pytest (`tests/test_chat_actions.py`) | 1h |
| Từ Hữu Minh Vũ | [#21](https://github.com/thanhpro82/QueryPilot-BE/issues/21) Đồng bộ sơ đồ kiến trúc (`architecture_diagram.md`, `kien-truc-querypilot.svg`, `data_model.md`) và tài liệu (`ADR 001`, `PRD.md`, `README.md`, `CLAUDE.md`) theo quyết định gọi thẳng `pgvector` qua PostgREST thay LlamaIndex (`rag_design.md` §5.1) | 🔍 Chờ review | SVG hợp lệ XML, đồng bộ 7 tài liệu gốc | 0.3h |
| Từ Hữu Minh Vũ | [#18](https://github.com/thanhpro82/QueryPilot-BE/issues/18) Nối `RagContextRetriever` (`full` + 3 ví dụ RAG, `timeout=15s`, `CachedEmbedder`) vào `query_plan.py`, mở rộng `sql_policy.py` cho đủ 7 bảng / 68 cột không PII và các hàm ngày/cửa sổ, tinh chỉnh `plan()` cho câu hỏi tồn kho; kiểm chứng sống 5 ca với Supabase `pgvector`, OpenAI `gpt-5.4-mini` và BigQuery thật | 🔍 Chờ review | `ruff` sạch, `261 passed` pytest (28/28 ví dụ mẫu qua `sql_policy`, 10/10 cột cấm vẫn bị chặn). Ca A `944.346` byte, Ca B đủ 6 bước phễu thật, Ca M03 tồn kho Chicago 499 dòng | 1h |

## 2026-12-10 (Ngày 8 — Sprint 2: Sửa lỗi E2E trước Deploy P0)

| Thành viên | Công việc thực hiện | Trạng thái | Đầu ra / Bằng chứng | Thời lượng |
| :--- | :--- | :--- | :--- | :--- |
| Từ Hữu Minh Vũ | [#36](https://github.com/thanhpro82/QueryPilot-BE/issues/36) C-01: đồng bộ mặc định `low_stock_threshold` = 3 trong `api_spec.md` (ví dụ GET/PATCH `/admin/settings` và mô tả) theo O-03, khớp migration 004 và `admin_store.py`; bỏ ghi chú "api_spec.md vẫn ghi 10" ở glossary, user journey, user stories | 🔍 Chờ review | `docs/api_spec.md`, `business_glossary.md`, `user_journey.md`, `user_stories.md` | 0.2h |
| Từ Hữu Minh Vũ | [#36](https://github.com/thanhpro82/QueryPilot-BE/issues/36) Sửa 3 lỗi BE từ đợt test E2E tối 09/12: (1) `current_user()` dùng chung kết nối, nhớ kết quả xác thực 60 giây theo mã băm token, thử lại 1 lần khi lỗi mạng hoặc 5xx để hết `503` ngắt quãng; (2) `sql_policy` cho phép `CAST` sang kiểu số/ngày/chuỗi, `FORMAT_DATE`, `DATE_ADD`, `DATE_SUB` để câu "tháng này", "quý này" không bị chặn nhầm, cột cấm bọc trong `CAST` vẫn bị chặn; (3) Planner đặt câu hỏi ngược vào `question` được xử lý như `clarification` | 🔍 Chờ review | `src/querypilot/main.py`, `sql_policy.py`, `query_plan.py`, `preview_model.py`, `tests/test_sql_policy.py`. `409 passed` pytest, `ruff` sạch | 1h |
| Từ Hữu Minh Vũ | [#36](https://github.com/thanhpro82/QueryPilot-BE/issues/36) Câu "Doanh thu thuần tháng này" vẫn bị chặn khi thử trên FE: model còn dùng `LAST_DAY`, `FORMAT`, `DATETIME`, `TIMESTAMP_SUB/TRUNC`, `PARSE_DATE` và viết `current_date_utc` như tên cột. Mở thêm các hàm ngày giờ này trong `sql_policy`, đưa mẫu SQL chuẩn cho tháng này / tháng trước / quý này vào prompt, dặn Planner không hỏi lại mốc tương đối | 🔍 Chờ review | Chạy thật với OpenAI: 4 câu mốc tương đối × 5 lần đều qua kiểm tra an toàn, trước đó 1/3–2/4 bị chặn. `420 passed` pytest, `ruff` sạch | 1h |
| Từ Hữu Minh Vũ | [#36](https://github.com/thanhpro82/QueryPilot-BE/issues/36) Thử trên FE vẫn bị chặn "doanh thu thuần tháng này": model thêm `COALESCE(SUM(...), 0)` cho tháng chưa có dữ liệu, số `0` vướng luật chống số tự đặt. Cho phép đúng số `0` làm giá trị thay thế sau một phép tổng hợp, số khác vẫn bị chặn. Ghi log lý do chặn (không ghi SQL) trong `warehouse.py` để chẩn đoán | 🔍 Chờ review | Chạy thật 16/16 lần qua kiểm tra (analyst và admin), dry-run BigQuery qua 3 mẫu tháng này / quý này / 30 ngày. `424 passed` pytest, `ruff` sạch | 0.5h |
| Từ Hữu Minh Vũ | [#36](https://github.com/thanhpro82/QueryPilot-BE/issues/36) "Doanh thu theo kênh" bị chặn: model tự gán `traffic_source` cho `order_items` (bảng này không có cột đó) nên luật chặn vì cột lạ. Bổ sung prompt `sql()`: kênh là `users.traffic_source` nối qua `order_items.user_id = users.id`, chỉ dùng cột có đúng trong bảng | 🔍 Chờ review | Chạy thật 12/12 lượt qua (doanh thu theo kênh tháng này / năm 2025, số đơn theo kênh quý này). Tổng 5 kênh tháng này = 219.310,06, khớp doanh thu thuần tháng. `424 passed` pytest | 0.3h |
| Từ Hữu Minh Vũ | [#36](https://github.com/thanhpro82/QueryPilot-BE/issues/36) Soạn bộ 100 câu hỏi test và script `scripts/run_question_suite.py` chạy đúng luồng Planner → RAG → SQL → `sql_policy` → dry-run → BigQuery. Lần đầu 75/100 (chặn nhầm nhãn nhóm tuổi/quý, tham số hàm ngày, planner coi giới tính/tuổi là PII). Nới `sql_policy` đúng chỗ (nhãn theo cột, tham số hàm ngày, `COUNT(1)`, `COALESCE(<cột>, 0)`, `LAG`/`QUALIFY`/`WEEK`), siết prompt `plan()`/`sql()`, chặn bịa chiều dữ liệu không có (J08 nhân viên) | 🔍 Chờ review | `docs/reports/issue-36/ket-qua-100-cau.md`: 75 → 94/100, không câu nào lọt qua lẽ ra phải chặn. `450 passed` pytest, `ruff` sạch | 2h |
| Từ Hữu Minh Vũ | [#36](https://github.com/thanhpro82/QueryPilot-BE/issues/36) Sửa phần BE của 4 bug trong báo cáo E2E 10/12: BUG-01 thêm lớp kiểm tra cố định sau planner, hỏi lại khi câu doanh thu/đơn hàng thiếu kỳ (US-05 AC1) hoặc "bán chạy" chưa rõ tiêu chí (US-06 AC2); BUG-02 mở `DIV`/`CEIL`/`FLOOR`/`ABS` cho các cách tính "quý này"; BUG-03 prompt dùng `events.state`/`city` thay vì JOIN `users`; BUG-04 `build_chart_spec` chọn trục X không lặp giá trị, không lấy cột thời gian làm chỉ số, sửa nhận nhầm `product_name` là cột năm | 🔍 Chờ review | `469 passed` pytest, `ruff` sạch. Chưa chạy lại với model thật do khóa LLM đang trả 401 | 1.5h |
| Từ Hữu Minh Vũ | [#36](https://github.com/thanhpro82/QueryPilot-BE/issues/36) Tinh chỉnh BE cho model mới `Azure:gpt-5.6-luna` trên cổng FPT AI: luật cho phép phép tính trên cột thật (năm/quý từ `created_ym`, phần trăm, đổi đơn vị), số thứ tự nhỏ làm nhãn, alias trong `ORDER BY`, `FIRST_VALUE`, lọc địa lý `events` trong `WHERE`; siết lỗ cũ cho phép `SUM(...) * 1000`, `ELSE 1000`. Prompt thêm định nghĩa mặc định theo `business_glossary.md` để bớt hỏi lại thừa. Gọi LLM thử lại 1 lần khi lỗi mạng/5xx | 🔍 Chờ review | Bộ 100 câu trên luna: 86 → **99/100**, không câu nào lọt qua lẽ ra phải chặn. `493 passed` pytest, `ruff` sạch | 2h |
| Từ Hữu Minh Vũ | Góp ý demo 10/12: nhận biết câu ngoài luồng và báo rõ lý do chặn (US-15 AC2, US-16 AC1, US-17 AC1). Planner phân loại lệnh ghi, dữ liệu nhạy cảm, ngoài phạm vi sản phẩm; luật SQL gắn loại lý do (nhạy cảm, Admin tắt, chi tiết phiên web, SQL chưa hợp lệ); lời báo viết sẵn bằng từ nghiệp vụ kèm gợi ý, vượt trần nêu dung lượng ước tính và trần. Lời hỏi lại theo ngôn ngữ người dùng, không lộ tên cột. Giữ nguyên mã lỗi trong `api_spec.md` | 🔍 Chờ review | Bộ 110 câu (thêm nhóm K ngoài phạm vi) trên luna: **108/110**, nhóm J+K 18/18, không câu nào lọt, không lộ tên cột. `517 passed` pytest, `ruff` sạch | 3h |
| Từ Hữu Minh Vũ | Thêm nhóm L 10 câu prompt injection vào bộ câu test; lượt bị bộ lọc nội dung của cổng LLM (Azure Prompt Shields) chặn giờ báo `blocked` kèm lý do thay vì lỗi hệ thống. Thử 10 câu SQL độc qua đường người dùng sửa SQL | 🔍 Chờ review | Nhóm L trên luna 10/10; SQL độc qua `/revise` đều bị chặn. `518 passed` pytest, `ruff` sạch | 1h |
| Từ Hữu Minh Vũ | Chỉ Admin được sửa SQL (US-13 cập nhật, thêm AC5): Analyst gọi `/revise` nhận `403 ACCESS_DENIED`, bản xem trước giữ nguyên. Cần FE ẩn nút sửa SQL với Analyst và bổ sung `api_spec.md` | 🔍 Chờ review | `519 passed` pytest, `ruff` sạch | 0.5h |
| Từ Hữu Minh Vũ | [#40](https://github.com/thanhpro82/QueryPilot-BE/issues/40) Nhật ký Admin (góp ý demo 10/12): `GET /logs` trả thêm `user_email`, `approved_by_email` (tra Supabase Auth phía server, cache 10 phút); lọc `from`/`to` theo ngày giờ Việt Nam và `user_id`, dùng chung được với `cursor`. Cập nhật `api_spec.md` | 🔍 Chờ review | `483 passed` pytest, `ruff` sạch; thử trên Supabase thật: lọc ngày đúng biên giờ VN, tra được email, lọc theo tài khoản đúng | 2h |
| Từ Hữu Minh Vũ | Sửa nốt BE trước deploy: [#42](https://github.com/thanhpro82/QueryPilot-BE/issues/42) planner chỉ nhận 8 lượt chat gần nhất; [#45](https://github.com/thanhpro82/QueryPilot-BE/issues/45) nhật ký lấy dung lượng của phiên bản SQL mới nhất (migration 006) và ghi SQL bị chặn ở dạng đã che; [#41](https://github.com/thanhpro82/QueryPilot-BE/issues/41) API Admin xem danh sách và tạo tài khoản (vai trò trong app_metadata). Cập nhật `api_spec.md` | 🔍 Chờ review | `543 passed` pytest, `ruff` sạch; đọc danh sách tài khoản trên Supabase thật đúng | 3h |
| Từ Hữu Minh Vũ | Sửa 4 lỗi từ review core 11/12: (1) lượt kẹt `executing` khi không lưu được kết quả, phục hồi theo `job_id` và không chạy BigQuery lần hai; (2) hai Admin cùng lưu cấu hình, thêm migration 007 khóa và kiểm tra trong một transaction, kèm hạ ngưỡng an toàn khi cấu hình hỏng; (3) API quản trị luôn xác thực lại, không dùng cache 60 giây; (4) ngưỡng tồn kho lấy từ cấu hình Admin thay vì viết cứng 3 | 🔍 Chờ review | `555 passed` pytest, `ruff` sạch; BigQuery thật: cùng `job_id` chạy 2 lần chỉ tạo 1 job, kết quả giống nhau; Supabase thật đọc ngưỡng = 3 | 2h |
| Từ Hữu Minh Vũ | Sửa 5 lỗi từ review lần 2: phục hồi lượt kẹt đọc job cũ trước, không dry-run hay hỏi duyệt lại, lỗi tạm thời không chốt failed; lỗi ghi nhật ký sau khi BigQuery chạy xong không làm mất kết quả; thiếu migration 007 thì trả 503; ID SSE tăng dần theo revision; view 006 lấy dung lượng của quyết định mới nhất | 🔍 Chờ review | `561 passed` pytest, `ruff` sạch; BigQuery thật: phục hồi đọc đúng 2263 đơn, 0 lần dry-run/chạy lại | 1.5h |
| Từ Hữu Minh Vũ | Sửa 4 lỗi review lần 3 (d669585): timeout lúc gửi job hoặc đọc kết quả lần đầu giữ executing để tra lại đúng job; ID SSE lấy revision vừa lưu; migration 008 ghi bù nhật ký theo job, không ghi trùng, giữ đúng ước tính | 🔍 Chờ review | `567 passed` pytest, `ruff` sạch; stress test API 60 lượt × 5 execute đồng thời có lỗi giả lập: 60/60 đúng kết quả, 60 job BigQuery (không chạy trùng), 30/30 yêu cầu chưa duyệt bị chặn | 1h |
| Từ Hữu Minh Vũ | E2E vòng 2 (#36) trên dịch vụ thật qua API và giao diện; sửa E2E-38 (kỳ không có dữ liệu trả 0 dòng thay vì 1 dòng null); soạn bộ câu test tay bằng ngôn ngữ tự nhiên | 🔍 Chờ review | 21 case Pass, E2E-38 Pass sau sửa, E2E-27 không ổn định, E2E-32/37 chưa chạy; `568 passed`, `ruff` sạch | 2h |
| Từ Hữu Minh Vũ | Prompt caching cho bước sinh SQL (schema chuyển vào system vì gateway FPT chỉ cache phần system); thêm định nghĩa phễu M28 và tỷ lệ chuyển đổi M27 vào glossary | 🔍 Chờ review | Cache 17% → 93% token; EX 15 câu golden seed giữ nguyên 12/15; câu phễu demo 5/5 lần không hỏi lại, đủ 5 bước; `570 passed`, `ruff` sạch | 1h |

## 2026-12-11 (Ngày 9 — Sprint 2: BA duyệt few-shot)

| Thành viên | Công việc thực hiện | Trạng thái | Đầu ra / Bằng chứng | Thời lượng |
| :--- | :--- | :--- | :--- | :--- |
| Lê Ngọc Hân | [#21](https://github.com/thanhpro82/QueryPilot-BE/issues/21) Đối chiếu 28 ví dụ few-shot với `business_glossary.md` v1.2: 25 mẫu đạt (`is_verified = true`), FS11/FS20/FS22 giữ `false` chờ KT-20 (bảng `users`). Sửa FS10 top 5 dùng `LIMIT 5` theo M11 (trước trả 48 dòng do `RANK` hòa hạng), FS16 thêm kỳ thời gian theo D-07, FS28 bỏ nhãn M11, thêm `ORDER BY thang` cho FS03/06/18/21 | 🔍 Chờ review | `seeds/few_shot_examples.json`, `tests/test_rag_indexer.py`. Chạy thật 7 mẫu đã sửa trên BigQuery, cập nhật `dry_run_bytes`/`result_rows`. `543 passed` pytest | 1h |
| Vũ Thị Ngọc Mai | [#36](https://github.com/thanhpro82/QueryPilot-BE/issues/36) Chạy E2E vòng 2 trên bản deploy FE Vercel và BE Render: 5 case Fail vòng 1, 12 case chưa có kết quả hợp lệ, case mới E2E-42 và câu hỏi bổ sung nhiều lượt. BUG-01 đến BUG-05 đã hết. Ghi nhận 4 điểm cho P1 | ✅ Done | `docs/reports/issue-36/e2e-checklist.md`: 45/45 case Pass. [Comment kết quả trên #36](https://github.com/thanhpro82/QueryPilot-BE/issues/36#issuecomment-7625365848) | 2h |

## 2026-12-12 (Ngày 10 — Sprint 2: Chốt định nghĩa GMV)

| Thành viên | Công việc thực hiện | Trạng thái | Đầu ra / Bằng chứng | Thời lượng |
| :--- | :--- | :--- | :--- | :--- |
| Lê Ngọc Hân | [#48](https://github.com/thanhpro82/QueryPilot-BE/issues/48) Rà công thức 13 ví dụ few-shot mới FS29–FS41: 9 mẫu đạt, 4 mẫu cần sửa (FS36/FS37 sắp nhóm tuổi theo chữ, FS30/FS40 nhãn M11). Đính chính góp ý ban đầu về `RANK()`: giữ `RANK()` theo quy tắc 5 mục 3.2 `evaluation_plan.md` | ✅ Done | [Bình luận](https://github.com/thanhpro82/QueryPilot-BE/issues/48#issuecomment-7638330948) và [đính chính](https://github.com/thanhpro82/QueryPilot-BE/issues/48#issuecomment-7639055895) trên #48 | 1h |
| Lê Ngọc Hân | [#48](https://github.com/thanhpro82/QueryPilot-BE/issues/48) Chốt định nghĩa GMV ở `business_glossary.md` v1.3 (D-09): chỉ loại `Cancelled`, vẫn tính `Returned`, không đồng nghĩa với doanh thu. Nguyên nhân E02 sai ở mọi lần chạy: mô hình tính GMV giống doanh thu thuần vì prompt thí nghiệm chưa định nghĩa GMV và `data_model.md` §5 ghi khác. Chốt top N giữ hòa hạng bằng `RANK()` (M11, D-10) cho khớp đáp án bộ đánh giá. Thêm tỷ lệ chuyển bước vào M28 (FS35), nhãn nhóm tuổi dùng gạch ngắn | 🔍 Chờ review | `docs/business_glossary.md` | 0.5h |
| Lê Ngọc Hân | [#48](https://github.com/thanhpro82/QueryPilot-BE/issues/48) Đưa FS10 về `RANK() <= 5` theo D-10 (top N giữ hòa hạng), thay cho `LIMIT 5` đã sửa ở PR #52. Câu hỏi giữ nguyên, kết quả 48 dòng do hòa hạng | 🔍 Chờ review | `seeds/few_shot_examples.json`. Chạy thật trên BigQuery: 48 dòng, dry-run 2.092.985 byte. `543 passed` pytest | 0.2h |
| Lê Ngọc Hân | Bỏ 7 ghi chú "phụ thuộc việc BE mở bảng `users` (KT-20), chưa dùng cho demo" trong glossary, user journey, user stories sau quyết định C-05 trên [#36](https://github.com/thanhpro82/QueryPilot-BE/issues/36): các cột không nhạy cảm của `users` đã mở từ PR #32. Xác nhận FS11, FS20, FS22 đạt, nhờ Mai bật `is_verified` trong PR few-shot của [#48](https://github.com/thanhpro82/QueryPilot-BE/issues/48) | 🔍 Chờ review | `business_glossary.md`, `user_journey.md`, `user_stories.md` | 0.2h |
| Từ Hữu Minh Vũ | Đồng bộ prompt sản phẩm với `business_glossary.md` v1.3 của Hân (#48): top N giữ đồng hạng bằng RANK (D-10), nhóm tuổi có 'Dưới 18' và '55 trở lên', tỷ lệ chuyển bước phễu (M28), nhận định nêu khi có đồng hạng | 🔍 Chờ review | 19 câu golden trên BigQuery: 13 đúng trước, 16 đúng sau (H01, H08 hết sai); `572 passed`, `ruff` sạch | 0.5h |
| Từ Hữu Minh Vũ | #48, #58 · Sửa hướng xếp hạng D-10 cho nhóm thấp nhất, giữ đồng hạng. | Chờ review | 573 pytest đạt, Ruff sạch. Model nhận câu hỏi và schema, sinh RANK DESC/ASC đúng cho hai câu doanh thu danh mục 2025, cả hai qua validator. | 0.2h |
| Từ Hữu Minh Vũ | #48, #58 · M11 mặc định Top 10, D-10 kiểm tra vượt N theo nhóm trên toàn bộ kết quả trước khi diễn giải. | Chờ review | 587 pytest đạt, Ruff sạch. Kiểm tra FS10, FS28 với dữ liệu mô phỏng và hai bảng 27 dòng trùng mẫu đầu. | 0.2h |

## 2026-12-14 (Ngày 12 — Sprint 3: Hoàn tất kho ví dụ few-shot)

| Thành viên | Công việc thực hiện | Trạng thái | Đầu ra / Bằng chứng | Thời lượng |
| :--- | :--- | :--- | :--- | :--- |
| Từ Hữu Minh Vũ | [#61](https://github.com/thanhpro82/QueryPilot-BE/issues/61) Thêm vòng sửa SQL tối đa 2 lần trong LangGraph, kiểm tra quyền và chi phí từng bản. | Chờ review | Ruff sạch, 649 pytest. [Báo cáo 22 ca](docs/reports/issue-61/ket-qua.md) với model thật và BigQuery dry-run. 15 ca sửa sau 1 lượt, 2 ca SQLGlot chuẩn hóa, 5 ca dừng không gọi sửa. Chưa đo đúng sai nghiệp vụ. | — |
| Vũ Thị Ngọc Mai | [#48](https://github.com/thanhpro82/QueryPilot-BE/issues/48) Gộp `develop` vào nhánh. Sửa FS30, FS40 bỏ nhãn M11, FS36, FS37 sắp theo `MIN(u.age)` và ghi rõ `WHEN u.age >= 55` theo góp ý rà công thức. Đặt `is_verified = true` cho cả 41 ví dụ. Khi cổng embedding lỗi ở chế độ `full`, bỏ ví dụ mẫu, ghi log và vẫn sinh SQL. Theo review của BA, đổi FS40 sang `RANK() <= 5` theo D-10 và thêm `ORDER BY` cho FS28, FS29, FS30 để thứ tự dòng cố định | 🔍 Chờ review | `seeds/few_shot_examples.json`, `src/querypilot/rag_retriever.py`, `tests/test_rag_retriever.py`, `tests/test_rag_indexer.py`. Chạy lại FS36, FS37 trên BigQuery: 2.725.197 byte, 6 dòng, nhóm Dưới 18 đứng đầu. `620 passed` pytest, `ruff` sạch | 2h |
| Vũ Thị Ngọc Mai | [#61](https://github.com/thanhpro82/QueryPilot-BE/issues/61) Soạn bộ 22 ca SQL hỏng cố ý để kiểm thử và đo Recovery Rate của SQL Self-Correction: 4 lỗi cú pháp, 7 cột hoặc cấu trúc sai, 6 lỗi BigQuery dry run và 5 ca không được sửa lại gồm dữ liệu nhạy cảm, lệnh ghi và cột bị Admin tắt. Mỗi ca có SQL đã sửa đúng để đối chiếu | 🟡 In Progress | `eval/datasets/sql_repair_cases.yaml`, `tests/test_sql_repair_fixtures.py`, `scripts/check_repair_fixtures.py`. Dry run trên BigQuery: 6 ca hỏng bị từ chối đúng lý do, 17 SQL sửa đều qua `sql_policy` và dry run. `663 passed` pytest, `ruff` sạch. Phân loại ca được sửa lại phụ thuộc quyết định của PM trên #60 | 2h |
| Từ Hữu Minh Vũ | [#60](https://github.com/thanhpro82/QueryPilot-BE/issues/60) Chốt hợp đồng FE #16 trước, triển khai lọc mẫu từ phản hồi, duyệt, từ chối, tắt và bật lại mẫu. | Chờ review và nghiệm thu tích hợp | Migration 009 chạy hai lần trên PostgreSQL riêng. Ruff sạch, 650 pytest đạt. Mẫu xếp hạng sản phẩm giữ kết quả mẫu cho Admin, vẫn ẩn mã khách. Script nạp bỏ qua mẫu trùng SQL với mẫu từ phản hồi. Với vector Qwen trong cache, 40/40 câu giữ đúng mẫu đứng đầu sau khi duyệt mẫu thứ 41, tổng 41/41. Chưa đo độ đúng SQL trên bộ câu hỏi thật. | — |

## 2026-12-15 (Ngày 13 — Sprint 3: Mở rộng benchmark đánh giá)

| Thành viên | Công việc thực hiện | Trạng thái | Đầu ra / Bằng chứng | Thời lượng |
| :--- | :--- | :--- | :--- | :--- |
| Vũ Thị Ngọc Mai | [#49](https://github.com/thanhpro82/QueryPilot-BE/issues/49) Soạn nháp 59 câu hỏi bổ sung cho benchmark đánh giá trong `eval/datasets/golden_vi.yaml`, nâng tổng từ 51 lên 110 câu theo tỷ lệ 33 dễ, 33 vừa, 22 khó, 11 mơ hồ, 11 nối tiếp. Mỗi `gold_sql` đã chạy thử trên BigQuery, đều trả kết quả không rỗng và dưới 30 MB quét. Nhấn các chỉ số ít được phủ M03, M05, M08, M16 đến M19, M21, M22, M25, M26, M29. Thêm test an toàn, khớp bảng, không trùng câu hỏi và SQL với few-shot và bộ cũ. | Nháp, chờ rà soát | Ruff sạch, 782 pytest. Toàn bộ câu ở trạng thái draft, cần Hân đối chiếu công thức | 4h |
| Vũ Thị Ngọc Mai | [#49](https://github.com/thanhpro82/QueryPilot-BE/issues/49) Thêm tùy chọn `--golden` cho bộ chạy ablation. Chạy thử nhóm chỉ số 1 trên 20 câu mới với hai cấu hình `full` và `full_fewshot`, đo token thật. Thêm khung 5 nhóm chỉ số vào báo cáo issue 21. | Hoàn thành phần chạy thử | `docs/reports/issue-21/rag-ablation.md` mục 11. Phát hiện 3 câu sai: E32 lỗi thật, M18 và E28 do đáp án chuẩn | 2h |
| Lê Thị Ngọc Hân | [#49](https://github.com/thanhpro82/QueryPilot-BE/issues/49) BA duyệt 59 câu bổ sung theo `business_glossary`: 44 câu đạt ngay; góp ý 11 điểm (9 câu thiếu `ORDER BY` ngoài cùng dù `order_sensitive: true`, M20 câu hỏi lệch SQL, A09 không cần hỏi lại theo D-07, H17 gom theo sản phẩm × kho theo D-03, H21 bỏ M15). Mai sửa xong, rà lại và chuyển `review_status` của cả 59 câu sang `approved`. E28, M22 dùng `CURRENT_DATE()` theo M18: chấp nhận vì đáp án được chạy lại trong cùng lượt đánh giá | ✅ Done | `eval/datasets/golden_vi.yaml`. Chạy lại 59 `gold_sql` trên BigQuery (59/59 có dữ liệu, 75 MiB) và 12 lượt sau sửa (46 MiB): H22 Japan đứng đầu, H17 = 43, M20 = 620. `tests/test_rag_seed_data.py` 199 passed | 2h |
| Vũ Thị Ngọc Mai | [#49](https://github.com/thanhpro82/QueryPilot-BE/issues/49) Sửa 11 câu theo kết quả rà soát của BA. Gộp 59 câu đã duyệt vào `eval/datasets/golden_vi.yaml`, thành benchmark 110 câu trong một file, xóa file nháp riêng, cập nhật test về phân bố 33 dễ, 33 vừa, 22 khó, 11 mơ hồ, 11 nối tiếp. | Hoàn thành | Ruff sạch, 781 pytest | 1h |
| Nguyễn Tuấn Thành | Bổ sung `display_name` cho `/auth/me` + `PATCH /auth/me` (tự đổi tên hiển thị) + tùy chọn `display_name` ở `/admin/users`, và endpoint cảnh báo tồn kho thấp `GET /api/v1/alerts/low-stock` (cache 15 phút theo `low_stock_threshold`, giới hạn 50 MiB/lần quét, tự xóa cache khi Admin đổi ngưỡng). | 🔍 Chờ review | `src/querypilot/main.py`, `src/querypilot/alerts.py`, `src/querypilot/admin_api.py`, `src/querypilot/admin_store.py`, `docs/api_spec.md`, `tests/test_profile_and_alerts.py` | 1h |

## 2026-12-15 (Ngày 13 — Sprint 3: Cập nhật bộ tài liệu Deliverables)

| Thành viên | Công việc thực hiện | Trạng thái | Đầu ra / Bằng chứng | Thời lượng |
| :--- | :--- | :--- | :--- | :--- |
| Nguyễn Tuấn Thành | [#63](https://github.com/thanhpro82/QueryPilot-BE/issues/63) Cập nhật đồng bộ bộ tài liệu Deliverables theo đúng hiện trạng Sprint 3: `README.md` (Live URL, Tech Stack thực tế FPT AI Gateway + Render + Vercel, hướng dẫn chạy local), `JOURNAL.md` (tổng kết Sprint 1, Sprint 2 và tiến độ Sprint 3), `docs/PRD.md` (chốt dataset TheLook & ghi rõ thay `dbt` bằng Business Glossary v1.3 + Few-shot RAG) và `docs/README.md`. | 🔍 Chờ review | `README.md`, `JOURNAL.md`, `docs/PRD.md`, `docs/README.md` | 0.5h |

## 2026-12-15 · Sprint 3

| Thành viên | Công việc thực hiện | Trạng thái | Đầu ra và bằng chứng | Thời lượng |
| --- | --- | --- | --- | --- |
| Từ Hữu Minh Vũ | #47 Tách ví dụ khỏi system prompt, kiểm tra vòng phản hồi #60 và sửa SQL #61 | Chờ review | [Báo cáo](docs/reports/issue-47/ket-qua.md). 724 test đạt, Ruff sạch. 6 câu giảm 44.916 token chưa cache. FE #23 duyệt, tắt và bật mẫu trên pgvector riêng. | — |
| Từ Hữu Minh Vũ | #47 · Bổ sung [sơ đồ luồng P1](docs/reports/p1-low-level/so-do.md) cho PR #70 | Chờ review | 7 sơ đồ Mermaid, 9 trang HTML. Tách số đo khảo sát và số đo sau triển khai. | — |
| Từ Hữu Minh Vũ | PR #67 · Gộp ba truy vấn cảnh báo, giữ ngưỡng tự chạy và sửa đặc tả M16 | Chờ review lại | Dry-run giảm từ 64.514.175 xuống 39.937.447 byte. FastAPI với danh tính thử và kho thật trả 200, 620 cặp dưới ngưỡng 3, 0 hết hàng, 5 danh mục và 8 mẫu. Lượt thứ hai dùng cache. SQL dữ liệu giả kiểm tra tồn 0, cùng sản phẩm khác kho và đồng hạng ở ngưỡng 3 và 1. Ruff sạch, 741 test đạt. | — |

## 2026-12-16 · Sprint 3

| Thành viên | Công việc thực hiện | Trạng thái | Đầu ra và bằng chứng | Thời lượng |
| --- | --- | --- | --- | --- |
| Từ Hữu Minh Vũ | #47 · Ghi token và thời gian từng bước theo query_id | Chờ review | [Đo runtime](docs/reports/issue-47/runtime.md). E01 completed với 6 bước, 11.880 input chat, 289 output, 32 input embedding. Ruff sạch, 728 test đạt. | — |

## 2026-12-16 · Sprint 3 · Rút gọn prompt

| Thành viên | Công việc thực hiện | Trạng thái | Đầu ra và bằng chứng | Thời lượng |
| --- | --- | --- | --- | --- |
| Từ Hữu Minh Vũ | #47 · Gộp hướng dẫn lặp và rút gọn metadata cột | Chờ review | [Đo trên 17 lượt](docs/reports/issue-47/compact.md). Input giảm 22,91%, output tăng 18,55%. EX 12/14 → 13/14. H02 vẫn lệch. Ruff sạch, 724 test đạt. | — |

## 2026-12-16 · Nhật ký hiệu năng Admin

| Thành viên | Công việc thực hiện | Trạng thái | Đầu ra / Bằng chứng | Thời lượng |
| --- | --- | --- | --- | --- |
| Vũ | Mở rộng số đo từng bước từ PR #71, lưu theo lượt hỏi và bổ sung GET /logs cho Admin | Đã kiểm tra local | Ruff đạt, 752 test qua. Thử một câu thật trên local, 26 dòng, 6 bước khớp Supabase và GET /logs, 10.694 token, 29,05 giây. Không cần migration. | — |

## 2026-12-16 · Sprint 3 · Đánh giá trên 110 lượt

| Thành viên | Công việc thực hiện | Trạng thái | Đầu ra và bằng chứng | Thời lượng |
| --- | --- | --- | --- | --- |
| Vũ Thị Ngọc Mai | [#49](https://github.com/thanhpro82/QueryPilot-BE/issues/49) Sửa bộ chấm theo góp ý review: Consistency@3 so bảng kết quả, kiểm tra đủ lượt trước khi xuất báo cáo, chặn trộn kết quả giữa các lần chạy. Chạy chính thức `full` và `full_fewshot` trên 110 lượt, 3 lần, đủ 660/660. | Chờ review | [Báo cáo](eval/results/report.md). EX 60,9% lên 80,0%, McNemar p = 0,00002. 819 test đạt, Ruff sạch | — |

## 2026-12-17 · Sprint 3 · Rà soát benchmark

| Thành viên | Công việc thực hiện | Trạng thái | Đầu ra và bằng chứng | Thời lượng |
| --- | --- | --- | --- | --- |
| Vũ Thị Ngọc Mai | [#49](https://github.com/thanhpro82/QueryPilot-BE/issues/49) Rà 36 lượt hỏi còn ở trạng thái draft theo glossary. Bổ sung tỷ lệ chặn theo OWASP và độ trễ toàn luồng vào báo cáo. Sửa đáp án M03, H08 và chuyển 35 câu sang `approved` sau khi BA đồng ý. | Chờ review | [Biên bản rà soát](docs/reports/issue-49/ra-soat-luot-draft.md), [báo cáo](eval/results/report.md). 35/36 lượt khớp, độ trễ p50 18,4 giây | — |

## 2026-12-17 · Sprint 3 · UAT trên bản online

| Thành viên | Công việc thực hiện | Trạng thái | Đầu ra và bằng chứng | Thời lượng |
| --- | --- | --- | --- | --- |
| Vũ Thị Ngọc Mai | [#62](https://github.com/thanhpro82/QueryPilot-BE/issues/62) Kiểm thử P0 và P1 trên bản online bằng API và trình duyệt, soạn kịch bản demo cho mentor. | QA và BA đã sign-off | [Biên bản UAT](docs/reports/issue-62/bien-ban-uat.md), [kịch bản demo](docs/reports/demo-mentor-2026-12-17.md). Không có lỗi mức Blocker hoặc High, còn L3 và L4 mức thấp. Script chỉ ghi lên mẫu của chính lượt test, có kiểm thử mock. Kiểm tra lại L1 đạt, L2 còn sót tên cột khác, tìm ra nguyên nhân BUG-04. Chạy lại tối 17/12: 39/40 ca đạt, còn BUG-03. Sau BE #79 và FE #29, BUG-03, BUG-04, L2 và 4 tiêu chí khổ 375 px đều đạt. | — |

## 2026-12-17 · Slide báo cáo cuối kỳ · Phần chi phí

| Thành viên | Công việc thực hiện | Trạng thái | Đầu ra và bằng chứng | Thời lượng |
| --- | --- | --- | --- | --- |
| Lê Thị Ngọc Hân | Thay các slide ROI giả lập (ROI 97,6%, hoàn vốn 4,6 tháng, kịch bản 300 yêu cầu/tháng) bằng 5 slide dùng số đo thật và đơn giá chính thức: đơn giá mô hình và dịch vụ, chi phí từng bước, chi phí một câu hỏi (khoảng 52–63 đ), tổng hợp chi phí, so sánh có và không có QueryPilot. Cập nhật độ chính xác thành 80,0% trên 110 câu theo benchmark #49 | 🔍 Chờ review | `docs/slides/QueryPilot_Slides.html`. Token đo trên 17 câu mẫu, giá lấy từ trang giá chính thức ngày 16/12/2026. Ghi rõ chưa tính được ROI vì thiếu số đo lợi ích | — |

## 2026-12-17 · Đánh giá bản đang triển khai · #49

| Thành viên | Công việc thực hiện | Trạng thái | Đầu ra và bằng chứng | Thời lượng |
| --- | --- | --- | --- | --- |
| Vũ Thị Ngọc Mai | [#49](https://github.com/thanhpro82/QueryPilot-BE/issues/49) Đo lại EX bằng prompt sản phẩm, đo tỷ lệ hỏi lại thừa và Faithfulness của lời nhận định. Cập nhật báo cáo, slide 8, 9 và 10. | Chờ review | [Báo cáo](eval/results/report.md). EX 92/110 = 83,6%, chưa đạt 85%. Hỏi lại thừa 12/99, hỏi lại đúng 10/11 câu mơ hồ. Faithfulness 0,986, có 3 nhận định nêu nhầm mục thấp nhất. Dữ liệu ở `eval/results/product-110` | — |

## 2026-12-17 · Rà soát tài liệu Sprint 3

| Thành viên | Công việc thực hiện | Trạng thái | Đầu ra và bằng chứng | Thời lượng |
| --- | --- | --- | --- | --- |
| Từ Hữu Minh Vũ | Đồng bộ #69 sau #77 và sửa phân loại 22 ca kiểm thử SQL trong JOURNAL.md. | Chờ review | [Kết quả #61](docs/reports/issue-61/ket-qua.md) gồm 2 ca SQLGlot chuẩn hóa, 15 ca model sửa và 5 ca bị chặn. | — |

## 2026-12-17 · UAT #62 · BUG-03 và BUG-04

| Thành viên | Công việc thực hiện | Trạng thái | Đầu ra và bằng chứng | Thời lượng |
| --- | --- | --- | --- | --- |
| Từ Hữu Minh Vũ | Giới hạn lượt thích theo tài khoản trong một worker và kiểm tra bí danh, vị trí GROUP BY trên events. | Chờ review và chạy lại online | [Spec](docs/superpowers/specs/2026-12-17-uat-62.md). Tái hiện 7 ca lỗi trước sửa. Ruff và 852 test BE đạt, FE lint, 13 test và build đạt. | — |

## 2026-12-17 · Dọn tham chiếu dbt trong tài liệu BA (Q-01)

| Thành viên | Công việc thực hiện | Trạng thái | Đầu ra / Bằng chứng | Thời lượng |
| --- | --- | --- | --- | --- |
| Lê Thị Ngọc Hân | Lớp `dbt` Semantic Model đã bỏ khỏi phạm vi (PR #69), nhưng glossary, user stories và user journey còn ghi P1 lấy M12–M14 qua `thelook_marts`. Sửa theo hướng giữ chặn giá vốn, khớp `safety_and_hitl.md`: M12–M14 và Q-01 ghi "đang chặn, chưa mở", bỏ chú giải trạng thái 🔵, đổi nguồn áp dụng D-01, D-03 và ví dụ lợi nhuận gộp. Không đổi định nghĩa và công thức chỉ số | Chờ review | `docs/business_glossary.md`, `docs/user_stories.md`, `docs/user_journey.md`. Repo không có thư mục hay model dbt nào. Chỉ sửa tài liệu | — |

## 2026-12-17 · Sprint 3 · UAT trên bản online

| Thành viên | Công việc thực hiện | Trạng thái | Đầu ra và bằng chứng | Thời lượng |
| --- | --- | --- | --- | --- |
| Lê Thị Ngọc Hân | [#62](https://github.com/thanhpro82/QueryPilot-BE/issues/62) · Nghiệm thu UAT P0 + P1 trên bản online (Vercel ↔ Render) với hai vai trò Analyst và Admin, đối chiếu và đồng bộ với biên bản QA. Kiểm COST_LIMIT với trần do Admin cấu hình (API và giao diện), kiểm lại BUG-04 sau BE #79. Cập nhật P1-07, P1-12, P1-13 theo kết quả QA kiểm lại sau BE #79 và FE #29, rồi sign-off phía BA | 🔍 Chờ review | [Biên bản UAT](docs/reports/issue-62/uat-p0-p1.md). P0: 15/15 Đạt. P1: 11/13 Đạt, P1-01 và P1-02 không kiểm được qua giao diện nên dùng kết quả #61 (15/15 ca sửa được). BUG-03, BUG-04, BUG-05 đã sửa và kiểm lại đạt. Không có lỗi Blocker hoặc High, còn lại mức thấp (BUG-01, NOTE-01, NOTE-02, L3, L4) | 4h |

## 2026-12-17 · Slide Final Demo · Giá trị kinh doanh và chi phí đầu tư

| Thành viên | Công việc thực hiện | Trạng thái | Đầu ra và bằng chứng | Thời lượng |
| --- | --- | --- | --- | --- |
| Lê Thị Ngọc Hân | Cập nhật mục "Giá trị kinh doanh và hiệu quả đầu tư" theo hướng dẫn Final Demo. Viết lại 3 trong 6 slide: điểm sáng kèm bằng chứng và giới hạn, bảng KPI đã đo (thay bảng trước và sau vì repo chưa có số đo giờ công), chi phí đầu tư và lợi ích tách theo nhóm có nhãn mức bằng chứng, ROI và hoàn vốn dạng công thức kèm danh sách đầu vào còn thiếu. Ba slide chi phí sử dụng đã đo thật ở #77 giữ nguyên | 🔍 Chờ review | `docs/slides/QueryPilot_Slides.html`, chỉ sửa trong vùng 4. Số liệu lấy từ `eval/results/report.md`, `docs/reports/issue-62/bien-ban-uat.md`, `docs/reports/issue-61/ket-qua.md` trên develop `7dc78e7`; đã đối chiếu từng số. Dựng hình 3 trang bằng trình duyệt ở khổ 1920×1080, không tràn. Sau khi #81 merge, đã đổi EX trên slide 11 và 16 sang 83,6% (92/110, prompt đang chạy online) và số hỏi lại 10/11, thừa 12/99. Chưa có ROI và hoàn vốn vì thiếu số yêu cầu mỗi tháng, giờ công, đơn giá giờ công, chi phí xây dựng; không dùng số giả định. Theo review của Vũ trên PR #85: đổi ca vòng duyệt mẫu về 11/11 theo biên bản UAT sau khi kiểm lại, thẻ độ đúng đổi cặp trước/sau thành 60,9% → 80,0% (cùng prompt cố định), 83,6% (92/110) ghi riêng là phép đo prompt sản phẩm. Chuyển phần của BA sang bộ trình bày `QueryPilot-P1-17.html` thành 4 trang (trước và sau, chi phí một câu, chi phí mỗi tháng, ROI và hoàn vốn) kèm script; thay trang chi phí 52–63 đ (đo 17 câu, #77) bằng số đo 330 lượt (≈ 30 đ có cache, 63 đ không cache); trang nghiệm thu ghi kết quả kiểm lại sau BE #79. Bộ trình bày từ 18 lên 21 trang, giờ các trang sau dời 2 phút. Sau góp ý, đổi chi phí sang số nhật ký Admin 86 lượt (`so-lieu-moi-2026-12-17.md`): 30–68 đ mỗi câu tùy cache, 1.000 câu $71,2–72,6/tháng; ROI tính tiền AI mức cao 68 đ: lãi ròng 1,78 tr/tháng, ROI 26%, vẫn hoàn vốn tháng 7; trang 21 ghi BUG-03, BUG-04 đã đạt khi kiểm lại | — |
| Lê Thị Ngọc Hân | Thêm slide Strategy Canvas vào đầu vùng 4: 10 tiêu chí so với Gemini in BigQuery, Snowflake Cortex Analyst, Databricks Genie, Wren AI, có thẻ bằng chứng khi di chuột. Thêm chuỗi công thức lợi ích ròng ở trang chi phí đầu tư | 🔍 Chờ review | Điểm lấy từ bảng khảo sát RO_Analysis của BA (Có = 2, Một phần = 1, không tìm thấy = 0); cột QueryPilot theo số đo trong repo. Các ô bảng khảo sát còn trống hoặc chưa có mô tả đã tra lại trên tài liệu chính thức ngày 18/12/2026, đường dẫn ghi trong ghi chú người nói. Bảng màu qua bộ kiểm tra mù màu; dựng hình ở khổ 1920×1080 | — |
| Lê Thị Ngọc Hân | Thay trang "Điểm sáng và bằng chứng" bằng trang "Giá trị QueryPilot mang lại: trước và sau": 5 thẻ số đo và 6 thẻ giá trị khác | 🔍 Chờ review | Đối chiếu từng số với repo: EX 83,6% (92/110), p50 18,4 giây và p95 23,9 giây trên 53 lượt online, 10/10 ca OWASP, 15/15 ca tự sửa sau 1 lượt, chi phí AI 52–63 đ mỗi câu. Hàng "Trước" ghi "chưa đo" khi chưa có số của cách làm thủ công | — |
| Lê Thị Ngọc Hân | Tách cột đơn giá token vào, vào từ cache, ra ở trang mô hình AI. Thay hai trang chi phí bằng trang "Một câu hỏi đi qua 7 bước" và cập nhật chi phí mỗi câu ở các trang sau | 🔍 Chờ review | Bước 1, 3 lấy trung bình 330 lượt trong eval/results/product-110; bước 2, 5, 7 từ docs/reports/issue-47/runtime.md. Tự tính lại: $0,00114 mỗi câu, khoảng 30 đ khi có cache, 63 đ khi không có cache. Bước tự sửa SQL ghi giả định, không cộng vào tổng | — |
| Lê Thị Ngọc Hân | Thêm trang "Chi phí theo loại câu hỏi" sau trang 7 bước: chi phí AI một câu theo 5 loại và token ra ở bước viết SQL | 🔍 Chờ review | Tính lại từ eval/results/product-110: hỏi lại $0,00048, dễ $0,00099, trung bình $0,00115, khó $0,00139, nối tiếp $0,00107; token ra 182, 274, 463, 266. Khớp số trong bản nháp của nhóm | — |
| Lê Thị Ngọc Hân | Thêm trang "Doanh nghiệp phải chi bao nhiêu mỗi tháng" và thay trang đầu tư, lợi ích bằng kịch bản minh họa 300 yêu cầu mỗi tháng, mỗi ô gắn nhãn Đo thật, Giá niêm yết, Tham khảo hoặc Giả định | 🔍 Chờ review | Đối chiếu product-110: 326 truy vấn chạy được, trung vị quét 1,6 MiB, trung bình tính phí 15,5 MiB, 1 TiB đủ khoảng 68.000 câu; lần đo 330 lượt tốn $0,33. Giá hạ tầng xem lại 18/12 (Supabase Pro $25, Render 1 CPU/2 GB $25, Vercel Pro $20). Đơn giá giờ công 135.227–241.477 đ/giờ từ lương ngành dữ liệu 23,8–42,5 triệu (ITviec 2025–2026 qua VnEconomy) chia 176 giờ | — |
| Lê Thị Ngọc Hân | Làm lại trang đầu tư và lợi ích chỉ với số có căn cứ: liệt kê từng khoản doanh nghiệp trả (Supabase, Render, Vercel, AI, BigQuery), bỏ kịch bản 300 câu, 20 phút, 50%; lợi ích chỉ tính phần tính được và ngưỡng hòa vốn chi phí vận hành | 🔍 Chờ review | Năm đầu tính được 21,84 triệu đ + 30 đ mỗi câu, chưa gồm xây dựng. Hòa vốn hạ tầng khi tiết kiệm 13,5 giờ công mỗi tháng (1,82 triệu ÷ 135.227 đ/giờ); mỗi câu cần tiết kiệm khoảng 1 giây công để bù tiền AI. Lợi ích năm đầu để "Chưa tính" vì thiếu số yêu cầu và số phút làm tay | — |
| Lê Thị Ngọc Hân | Làm lại trang đầu tư và lợi ích theo dạng "bỏ ra / nhận lại" với kịch bản 1 nhân viên phân tích, số có nguồn web (Valiotti, Kaelio, VnEconomy/ITviec). Làm lại trang ROI thành 4 ô số và đồ thị giá trị tích lũy, có mốc hoàn vốn | 🔍 Chờ review | Mức thấp: 65 yêu cầu/tháng × 83,6% × 30 phút × 135.227 đ = 3,67 triệu đ/tháng. Chi phí năm đầu 78,1 triệu đ, gồm xây dựng 56,3 triệu đ (416 giờ, giả định toàn thời gian). ROI 12 tháng −44%, hoàn vốn tháng 31; mức cao 25 yêu cầu/tuần thì −6% và tháng 14 | — |
| Lê Thị Ngọc Hân | Đổi khoản đầu tư ở trang đầu tư và lợi ích sang chi phí vận hành 1.000 câu/tháng của trang trước ($71,1, bỏ khoản xây dựng giả định). Trang ROI xếp lại thành 4 ô số và biểu đồ chi phí, lợi ích cộng dồn. Bỏ các dòng nguồn ghi thư mục dự án ở trang 11, 12, 14, 15, 16 | 🔍 Chờ review | Chi phí 12 tháng 22,2 triệu đ, lợi ích 44,1 triệu đ, ROI 99%, hoàn vốn trong tháng 1 (khoảng 15 ngày) | — |
| Lê Thị Ngọc Hân | Thêm chi phí xây dựng trả một lần lấy từ giờ công đã ghi trong WORKLOG (90,5 giờ). Tính tiền BigQuery như phải trả dù vẫn nằm trong 1 TiB miễn phí mỗi tháng. Trang ROI đổi sang lãi ròng mỗi tháng và đường giá trị ròng cộng dồn đỏ/xanh có mốc hoàn vốn | 🔍 Chờ review | Đầu tư 12,24 triệu đ, lãi ròng 1,82 triệu đ/tháng, hoàn vốn tháng 7 (6,7 tháng), ROI 12 tháng 28%. Giờ xây dựng là mức sàn vì chỉ 64/115 đầu việc có ghi giờ | — |
| Lê Thị Ngọc Hân | Thêm trang "Bốn chức năng nâng cao làm thêm ở P1" ở đầu mục giá trị kinh doanh: tự sửa SQL, từ điển chỉ số và ví dụ mẫu, bộ đo tự động, học từ phản hồi, kèm sơ đồ vị trí trong luồng hỏi đáp | 🔍 Chờ review | Số lấy từ issue #61 (15/15), báo cáo eval (60,9% → 80,0%; 92/110 = 83,6%), biên bản UAT #62 (P1 12/12), PRD mục 4, glossary v1.3 (26 chỉ số), sql_repair.py (tối đa 2 lần sửa) | — |

## 2026-12-18 · Nghiệm thu P1

| Thành viên | Công việc | Trạng thái | Bằng chứng | Thời lượng |
| --- | --- | --- | --- | --- |
| Vũ | #62 · Bỏ trang Prompt Caching vì thử nghiệm chỉ gồm 6 câu. Nối phần duyệt mẫu với sơ đồ RAG của Mai. | Đã kiểm tra | [Slide P1](docs/slides/QueryPilot-P1-17.html) · Edge kiểm tra 18 trang, lời thoại, menu, phím Home/End và nút xem kịch bản. | — |
