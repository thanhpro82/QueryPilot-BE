# 🗓️ Delivery Plan — Kế hoạch Triển khai 18 Ngày (03/12 → 21/12/2026)

> **Mục tiêu tiến độ:** Toàn đội có đúng **18 ngày** đến hạn kết thúc thực tập (`21/12/2026`). Nguyên tắc làm việc là **chốt Dataset + BA Spec + Hợp đồng API trong 2–3 ngày đầu**, sau đó code song song không chờ nhau, hoàn tất bản chạy sống **P0 trước `14/12`**, làm **P1 + chấm Eval từ `14/12 – 18/12`**, và dành **3 ngày cuối đóng gói demo**.

---

## 1. Phân vai 4 Thành viên & Trách nhiệm Sở hữu

| Thành viên | Vai trò trong nhóm | Nhánh sở hữu chính (Ownership) | Người Review PR chéo |
| :--- | :--- | :--- | :--- |
| **Thành** | **PM + Frontend Dev** | - Quản trị dự án (`PRD`, `delivery_plan`, GitHub Issues, theo dõi tiến độ ngày/tuần, Slide & Kịch bản Demo, nghiệm thu UAT).<br>- Phụ trách phát triển repo **`QueryPilot-FE`** (Next.js + Recharts + Supabase Auth). | **Vũ** |
| **Vũ** | **Tech Lead + DevOps + Core BE Dev** | - Thiết kế kiến trúc hệ thống (`architecture_diagram.md`, `adr/`), hợp đồng `api_spec.md` và cổng an toàn `safety_and_hitl.md`.<br>- Dựng khung FastAPI, luồng điều phối LangGraph Agent, tích hợp thực thi & `dry_run` trên BigQuery, ghi log truy vấn runtime.<br>- Thiết lập Docker, CI/CD và triển khai online (Vercel + Render/Railway). | **Mai** |
| **Hân** | **BA + Dev** | - Xây dựng trọn bộ **Tài liệu BA** (`docs/user_stories.md` kèm Acceptance Criteria, `docs/user_journey.md` luồng hỏi đáp/hỏi lại/HITL, `docs/business_glossary.md` từ điển chỉ số nghiệp vụ tiếng Việt).<br>- Xây dựng lớp `dbt` semantic model dựa trên bộ chỉ số BA sau khi chốt dataset, và tham gia phát triển tính năng ứng dụng. | **Thành** |
| **Mai** | **QA Lead + Data/RAG Dev** | - Khảo sát, lựa chọn **Dataset quy mô lớn** (chốt domain cho dự án), nạp lên **Google BigQuery** và đặc tả `docs/data_model.md`.<br>- Xây dựng tầng truy xuất Schema & Few-shot bằng `LlamaIndex` + vector DB (`pgvector`) và phối hợp nhánh tự sửa lỗi SQL.<br>- Cầm trịch QA & Evaluation: viết `docs/evaluation_plan.md`, xây dựng bộ câu hỏi mẫu đo Execution Accuracy (`eval/results/report.md`) và kiểm thử E2E/Safety. | **Hân** |

---

## 2. Các Cổng Thời gian Đếm ngược (Milestones 03/12 → 21/12)

### 🔹 Giai đoạn 1: Khởi động, Chốt Domain Dataset & Hợp đồng Kỹ thuật (`03/12 – 05/12` — 3 ngày)
- **`03/12` (Ngày 1):** PM khởi tạo 2 repo (`QueryPilot-BE`, `QueryPilot-FE`), ban hành `PRD.md`, `delivery_plan.md`, quy trình Git + luật Vibe Code Spec-Driven, cài đặt Git Hooks tự động ghi log (`PROGRESS.md`, `.ai-log/`) và giao GitHub Issues mở màn.
- **`04/12 – 05/12` (Ngày 2–3 — Cổng khóa Dataset, BA & Spec):**
  - **Mai** tìm và chốt bộ dataset lớn (chốt domain), nạp bảng lên BigQuery, hoàn thành `docs/data_model.md` và khung `docs/evaluation_plan.md`.
  - **Hân** hoàn thành bộ tài liệu BA (`docs/user_stories.md`, `docs/user_journey.md`, `docs/business_glossary.md` bám theo domain dataset đã chốt).
  - **Vũ** hoàn thành `docs/architecture_diagram.md`, `docs/adr/`, khóa `docs/api_spec.md` + `docs/safety_and_hitl.md` và dựng khung xương FastAPI.
  - **Thành** dựng khung giao diện `QueryPilot-FE` bám theo luồng User Journey của Hân và API Contract của Vũ.

### 🔹 Giai đoạn 2: Xây dựng & Ghép nối Luồng P0 Cơ bản (`06/12 – 13/12` — 8 ngày)
- **`08/12` (Checkpoint Walking Skeleton):** Nối thông lần đầu từ màn hình Chat (FE) → FastAPI/LangGraph (BE) → LlamaIndex Schema RAG → BigQuery → trả bảng dữ liệu thật lên giao diện.
- **`11/12` (Checkpoint HITL & Governance):** Chạy hoàn chỉnh cơ chế ước tính `bytes scanned`, màn hình xác nhận duyệt SQL **HITL**, hỏi lại khi câu hỏi mơ hồ, phân quyền `Analyst` / `Admin` và ghi log truy vấn.
- **`13/12` (Cổng Hoàn tất P0 — Deploy Online lần 1):** Đưa cả `QueryPilot-FE` (Vercel) và `QueryPilot-BE` (Render/Railway) chạy sống trên Internet. Đạt đủ toàn bộ yêu cầu mức **Cơ bản**.

### 🔹 Giai đoạn 3: Tính năng Nâng cao P1 & Đo lường Eval (`14/12 – 18/12` — 5 ngày)
- **`14/12 – 16/12`:** Triển khai nhánh Agent tự sửa lỗi SQL khi chạy thất bại (Self-Correction), hoàn thiện `dbt` semantic layer theo `business_glossary.md`, và tính năng học thêm few-shot từ phản hồi người dùng.
- **`17/12 – 18/12` (Cổng Bằng chứng Eval & Đóng băng Tính năng):** Mai chạy bộ kiểm thử tự động trên tập câu hỏi mẫu tiếng Việt, xuất báo cáo độ chính xác vào `eval/results/report.md`. Hết ngày `18/12` **đóng băng tính năng mới (Feature Freeze)**, chỉ tập trung sửa lỗi tồn đọng.

### 🔹 Giai đoạn 4: Đóng gói & Bảo vệ Dự án (`19/12 – 21/12` — 3 ngày)
- **`19/12 – 20/12`:** Kiểm tra chéo toàn bộ 10 hạng mục bàn giao (`README.md`, `JOURNAL.md`, `WORKLOG.md`, `PROGRESS.md`, `.ai-log/`, `eval/results/report.md`, Live URL), hoàn thiện Slide thuyết trình, quay Video Demo (< 5 phút) và tổng duyệt.
- **`21/12/2026`:** **Báo cáo & Kết thúc kỳ thực tập.**

---

## 3. Quy tắc Phối hợp Bắt buộc

1. **Chốt Domain trước trưa `04/12`:** Ngay khi Mai tìm được 2–3 phương án dataset lớn khả thi, cả nhóm chốt nhanh trong 15 phút để Hân bám đúng domain viết `business_glossary.md` và Vũ/Mai cấu hình kết nối BigQuery.
2. **Tự động hóa theo dõi Log:** 100% thành viên ngay sau khi `git clone` bắt buộc chạy `scripts/setup_hooks.ps1` (hoặc `scripts/setup_hooks.sh`) để mọi commit tự động ghi vào `PROGRESS.md` và mọi phiên dùng AI tự động lưu vào `.ai-log/session.jsonl` khi `git push`.
