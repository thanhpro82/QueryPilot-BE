# 🗓️ Delivery Plan — Kế hoạch Triển khai 18 Ngày (03/12 → 21/12/2026)

> **Mục tiêu tiến độ:** Toàn đội có đúng **18 ngày** đến hạn kết thúc thực tập (`21/12/2026`). Nguyên tắc làm việc là **khóa hợp đồng giao tiếp FE–BE trong 2 ngày đầu**, code song song không chờ nhau, hoàn tất bản chạy sống **P0 trước `14/12`**, làm **P1 + chấm Eval từ `14/12 – 18/12`**, và dành **3 ngày cuối đóng gói demo**.

---

## 1. Phân vai 4 Thành viên & Trách nhiệm Sở hữu

| Thành viên | Vai trò trong nhóm | Nhánh sở hữu chính (Ownership) | Người Review PR chéo |
| :--- | :--- | :--- | :--- |
| **Thành** | **PM + Frontend Dev** | - Quản trị dự án (`PRD`, `delivery_plan`, Issues, tiến độ ngày/tuần, Slide & Kịch bản Demo, nghiệm thu UAT).<br>- Phụ trách phát triển repo **`QueryPilot-FE`** (Next.js + Recharts + Supabase Auth). *(Xác nhận chốt lần cuối cùng Vũ tại buổi Kick-off).* | **Vũ** |
| **Vũ** | **Tech Lead + DevOps + Core BE Dev** | - Chốt kiến trúc hệ thống (`architecture_diagram.md`, `adr/`), hợp đồng `api_spec.md` và cổng an toàn `safety_and_hitl.md`.<br>- Dựng khung FastAPI, luồng điều phối LangGraph Agent, tích hợp thực thi & `dry_run` trên BigQuery, ghi log truy vấn runtime.<br>- Thiết lập Docker, CI/CD và triển khai online (Vercel + Render/Railway). | **Mai** |
| **Hân** | **BA + Data Dev** | - Phân tích nghiệp vụ, chuẩn bị và đẩy bộ dữ liệu lớn lên **Google BigQuery**, viết `data_model.md` và từ điển giải thích bảng/cột tiếng Việt.<br>- Xây dựng lớp chuẩn hóa dữ liệu & chỉ số nghiệp vụ bằng `dbt` semantic model; phối hợp cung cấp metadata cho chức năng Admin. | **Thành** |
| **Mai** | **QA Lead + RAG Dev** | - Xây dựng tầng truy xuất ngữ cảnh Schema & Few-shot bằng `LlamaIndex` + vector DB (`pgvector`), luồng tự tối ưu few-shot và phối hợp nhánh Agent tự sửa lỗi SQL.<br>- Cầm trịch chất lượng toàn dự án: viết `evaluation_plan.md`, xây dựng bộ câu hỏi mẫu tiếng Việt đo Execution Accuracy (`eval/results/report.md`) và kiểm thử an toàn/E2E. | **Hân** |

---

## 2. Các Cổng Thời gian Đếm ngược (Milestones 03/12 → 21/12)

### 🔹 Giai đoạn 1: Khởi động & Khóa Hợp đồng Kỹ thuật (`03/12 – 05/12` — 3 ngày)
- **`03/12` (Ngày 1):** PM khởi tạo 2 repo (`QueryPilot-BE`, `QueryPilot-FE`), ban hành `PRD.md`, `delivery_plan.md`, quy trình Git + luật Vibe Code Spec-Driven và cài đặt Git Hooks tự động ghi log (`PROGRESS.md`, `.ai-log/`). Họp Kick-off 30 phút chia thẻ việc đầu tiên.
- **`04/12 – 05/12` (Ngày 2–3 — Cổng khóa Spec):**
  - **Hân** chốt bộ dữ liệu lớn trên BigQuery + hoàn thành `docs/data_model.md`.
  - **Vũ** hoàn thành `docs/architecture_diagram.md`, `docs/api_spec.md`, `docs/safety_and_hitl.md` và dựng khung xương FastAPI.
  - **Mai** hoàn thành `docs/evaluation_plan.md` + khung bộ câu hỏi mẫu đợt 1 & cấu trúc kho vector.
  - **Thành** dựng khung giao diện `QueryPilot-FE` chạy trên dữ liệu giả lập ngay khi `api_spec.md` được chốt.

### 🔹 Giai đoạn 2: Xây dựng & Ghép nối Luồng P0 Cơ bản (`06/12 – 13/12` — 8 ngày)
- **`08/12` (Checkpoint Walking Skeleton):** Nối thông lần đầu từ màn hình Chat (FE) → FastAPI/LangGraph (BE) → BigQuery → trả bảng dữ liệu thật lên giao diện.
- **`11/12` (Checkpoint HITL & Governance):** Chạy hoàn chỉnh cơ chế ước tính `bytes scanned`, màn hình xác nhận duyệt SQL **HITL**, hỏi lại khi câu hỏi mơ hồ, phân quyền `Analyst` / `Admin` và ghi log truy vấn.
- **`13/12` (Cổng Hoàn tất P0 — Deploy Online lần 1):** Đưa cả `QueryPilot-FE` (Vercel) và `QueryPilot-BE` (Render/Railway) chạy sống trên Internet. Đạt đủ toàn bộ yêu cầu mức **Cơ bản**.

### 🔹 Giai đoạn 3: Tính năng Nâng cao P1 & Đo lường Eval (`14/12 – 18/12` — 5 ngày)
- **`14/12 – 16/12`:** Triển khai nhánh Agent tự sửa lỗi SQL khi chạy thất bại (Self-Correction), hoàn thiện `dbt` semantic layer, tính năng học thêm few-shot từ phản hồi người dùng.
- **`17/12 – 18/12` (Cổng Bằng chứng Eval & Đóng băng Tính năng):** Mai chạy bộ kiểm thử tự động trên tập câu hỏi mẫu, xuất báo cáo độ chính xác vào `eval/results/report.md`. Hết ngày `18/12` **đóng băng tính năng mới (Feature Freeze)**, chỉ tập trung sửa lỗi tồn đọng.

### 🔹 Giai đoạn 4: Đóng gói & Bảo vệ Dự án (`19/12 – 21/12` — 3 ngày)
- **`19/12 – 20/12`:** Kiểm tra chéo toàn bộ 10 hạng mục bàn giao (`README.md`, `JOURNAL.md`, `WORKLOG.md`, `PROGRESS.md`, `.ai-log/`, `eval/results/report.md`, Live URL), hoàn thiện Slide thuyết trình, quay Video Demo (< 5 phút) và tổng duyệt.
- **`21/12/2026`:** **Báo cáo & Kết thúc kỳ thực tập.**

---

## 3. Điểm Cần Xác nhận trong Buổi Họp Kick-off Đầu tiên

1. **Chủ đề bộ dữ liệu lớn trên BigQuery (Hân đề xuất, cả nhóm chốt):** Chọn mảng dữ liệu có quy mô lớn và gần gũi nghiệp vụ đề bài (ví dụ: *Bán hàng & Tồn kho Đại lý Ô tô* hoặc *Bất động sản*) để Hân nạp lên BigQuery ngay trong ngày `04/12`.
2. **Phối hợp phần Frontend `QueryPilot-FE` (Thành & Vũ chốt):** Thành nhận dựng chính giao diện `QueryPilot-FE`, Vũ hỗ trợ review kỹ thuật kết nối Auth/API và cấu hình deploy Vercel.
3. **Cam kết tuân thủ quy trình theo dõi tự động:** 100% thành viên sau khi `git clone` phải chạy ngay script cài đặt Git Hooks (`scripts/setup_hooks.ps1` hoặc `scripts/setup_hooks.sh`) để code xong commit/push là hệ thống tự động ghi nhận vào `PROGRESS.md` và `.ai-log/` mà không bị sót bằng chứng làm việc.
