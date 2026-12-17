# 🗓️ Delivery Plan — Roadmap 3 Sprint (03/12 → 21/12/2026)

> **Bảng Quản lý Dự án Trực tuyến (GitHub Project #6):** https://github.com/users/thanhpro82/projects/6  
> **Tổng thời gian:** **18 ngày** chia gọn thành **3 Sprint** (`Sprint 1: 03–08/12`, `Sprint 2: 09–14/12`, `Sprint 3: 15–21/12`).

---

## 1. Sơ đồ Roadmap Tổng thể 3 Sprint

```mermaid
flowchart LR
    subgraph S1["🏃 Sprint 1 (03/12 – 08/12)"]
        direction TB
        S1_A["Khởi tạo 2 Repo, Auto-Hooks & PR Check"]
        S1_B["Chốt Dataset BigQuery + BA/Arch/API/Eval Specs"]
        S1_C["Walking Skeleton: FE ↔ FastAPI ↔ BigQuery"]
        S1_A --> S1_B --> S1_C
    end

    subgraph S2["🚀 Sprint 2 (09/12 – 14/12)"]
        direction TB
        S2_A["LangGraph Đa lượt + Hỏi lại khi mơ hồ"]
        S2_B["BigQuery dry_run Bytes Scanned + Duyệt HITL"]
        S2_C["Bảng + Biểu đồ Recharts + Admin Logs & Deploy P0"]
        S2_A --> S2_B --> S2_C
    end

    subgraph S3["🏁 Sprint 3 (15/12 – 21/12)"]
        direction TB
        S3_A["P1: Self-Correction SQL + Self-Learning Few-shot + Glossary v1.3 (thay dbt)"]
        S3_B["Chấm điểm Execution Accuracy (eval/) & Freeze 18/12"]
        S3_C["Đóng gói 10 Deliverables, Slide, Video & Bảo vệ 21/12"]
        S3_A --> S3_B --> S3_C
    end

    S1 ==>|"08/12: Thông luồng cơ bản"| S2
    S2 ==>|"14/12: Xong 100% P0 Online"| S3
```

---

## 2. Phân vai 4 Thành viên & Ma trận Review Chéo

| Thành viên | GitHub | Vai trò trong nhóm | Nhánh sở hữu chính (Ownership) | Người Review PR |
| :--- | :--- | :--- | :--- | :--- |
| **Thành** | `@thanhpro82` | **Project Manager (PM)** | - Quản trị dự án (`PRD`, `delivery_plan`, GitHub Project `#6`, theo dõi tiến độ 3 Sprint, review hợp đồng giao tiếp, Slide & Kịch bản Demo, nghiệm thu UAT).<br>- Hỗ trợ gỡ nghẽn (unblock) cho Frontend / Backend ở các mốc cao điểm. | **Vũ** (`@thmvu`) |
| **Vũ** | `@thmvu` | **Tech Lead + DevOps + Core BE** | - Thiết kế kiến trúc (`architecture_diagram.md`, `adr/`), hợp đồng `api_spec.md` & `safety_and_hitl.md`.<br>- Dựng FastAPI, điều phối LangGraph Agent, tích hợp thực thi & `dry_run` trên BigQuery, ghi log truy vấn runtime.<br>- Thiết lập Docker, CI/CD và triển khai online (Vercel + Render/Railway). | **Mai** (`@meo225`) |
| **Hân** | `@Nghanle05` | **BA + Frontend Dev** | - Xây dựng trọn bộ **Tài liệu BA** (`docs/user_stories.md`, `docs/user_journey.md`, `docs/business_glossary.md` v1.3).<br>- Phát triển chính repo **`QueryPilot-FE`** (Next.js + Recharts + Supabase Auth) và phối hợp cùng Mai chuẩn hóa tầng chỉ số nghiệp vụ (*kế hoạch ban đầu dự kiến `dbt`; phạm vi nghiệm thu thay bằng **Business Glossary v1.3 + 41 Verified Few-shot***). | **Thành** (`@thanhpro82`) |
| **Mai** | `@meo225` | **QA Lead + Data/RAG Dev** | - Khảo sát, lựa chọn **Dataset quy mô lớn** (chốt domain), nạp lên **Google BigQuery** và viết `docs/data_model.md`.<br>- Xây dựng tầng truy xuất Schema & Few-shot trực tiếp trên `pgvector` (Supabase PostgREST RPC, cập nhật `rag_design.md` §5.1), xây kho 41 ví dụ few-shot đã kiểm duyệt (*thay thế cho `dbt` ở kế hoạch ban đầu*) & kiểm thử nhánh tự sửa lỗi SQL.<br>- Cầm trịch QA & Evaluation: viết `docs/evaluation_plan.md`, xây dựng bộ câu hỏi mẫu đo Execution Accuracy (`eval/results/report.md`). | **Hân** (`@Nghanle05`) |

---

## 3. Chi tiết Kế hoạch Từng Sprint

### 🏃 Sprint 1: Foundation, Dataset, Specs & Walking Skeleton (`03/12` → `08/12` — 6 ngày)
**Mục tiêu chốt Sprint 1 (`08/12`):** Chốt xong Domain Dataset trên BigQuery, khóa toàn bộ tài liệu BA + Kiến trúc + Hợp đồng API + Kế hoạch Eval, và dựng thông luồng dọc cơ bản đầu tiên (Walking Skeleton).

- **`03/12 – 05/12` (Khóa Dataset & Spec):**
  - **Mai (`@meo225`):** Tìm và chốt bộ dataset lớn, nạp bảng lên BigQuery, hoàn thành `docs/data_model.md` ([BE #1](https://github.com/thanhpro82/QueryPilot-BE/issues/1)) và khung `docs/evaluation_plan.md` ([BE #4](https://github.com/thanhpro82/QueryPilot-BE/issues/4)).
  - **Hân (`@Nghanle05`):** Hoàn thành bộ tài liệu BA `user_stories.md`, `user_journey.md`, `business_glossary.md` ([BE #2](https://github.com/thanhpro82/QueryPilot-BE/issues/2)).
  - **Vũ (`@thmvu`):** Hoàn thành `architecture_diagram.md`, `adr/`, khóa `api_spec.md` + `safety_and_hitl.md` ([BE #3](https://github.com/thanhpro82/QueryPilot-BE/issues/3)).
- **`05/12 – 08/12` (Khung Ứng dụng & Nối luồng đầu tiên):**
  - **Vũ (`@thmvu`):** Dựng khung FastAPI + CI (`ruff`, `pytest`) + adapter BigQuery chỉ đọc & `dry_run` ([BE #5](https://github.com/thanhpro82/QueryPilot-BE/issues/5)).
  - **Hân (`@Nghanle05`):** Dựng khung Next.js + Recharts + Supabase Auth + Mock UI theo `user_journey.md` & `api_spec.md` ([FE #1](https://github.com/thanhpro82/QueryPilot-FE/issues/1)).
  - **Thành (`@thanhpro82`):** Rà soát sự ăn khớp giữa BA – Data – API Spec, điều phối ghép nối Walking Skeleton cuối Sprint 1.

---

### 🚀 Sprint 2: Complete P0 Core & Live Deploy (`09/12` → `14/12` — 6 ngày)
**Mục tiêu chốt Sprint 2 (`14/12`):** Hoàn thiện **100% tính năng mức Cơ bản (P0)** và triển khai chạy sống trên Internet (**Vercel** cho FE + **Render/Railway** cho BE).

- **Vũ (`@thmvu`):** Hoàn thiện luồng LangGraph P0 (nhớ ngữ cảnh hội thoại, phát hiện câu hỏi mơ hồ để hỏi lại, kiểm tra `bytes scanned` qua BigQuery `dry_run`, cổng tạm dừng/tiếp tục **HITL**, ghi log truy vấn runtime) & cấu hình deploy BE.
- **Mai (`@meo225`):** Tích hợp `pgvector` trên Supabase (đọc metadata bảng/cột và truy xuất few-shot mẫu tiếng Việt qua RPC) cắm vào LangGraph; chuẩn bị bộ câu hỏi kiểm thử P0.
- **Hân (`@Nghanle05`):** Nối API thật trên `QueryPilot-FE` cho toàn bộ màn Chat đa lượt, thẻ xác nhận SQL **HITL**, Bảng kết quả + Biểu đồ **Recharts** + Lời giải thích, trang **Admin** quản lý Schema/Logs & phối hợp Vũ deploy lên Vercel.
- **Thành (`@thanhpro82`):** Kiểm thử nghiệm thu nghiệp vụ (UAT) toàn bộ luồng `Analyst` / `Admin`, hỗ trợ Hân & Vũ gỡ nghẽn tích hợp FE–BE ở cổng chốt P0 ngày `14/12`.

---

### 🏁 Sprint 3: P1 Advanced, Spider Eval & Demo Freeze (`15/12` → `21/12` — 7 ngày)
**Mục tiêu chốt Sprint 3 (`21/12`):** Bổ sung các tính năng **Nâng cao (P1)**, đo đạc bằng chứng **Execution Accuracy** thực nghiệm và đóng gói bảo vệ dự án.

- **`15/12 – 17/12` (Triển khai P1):**
  - **Mai & Vũ:** Nhánh Multi-Agent tự sửa lỗi SQL khi truy vấn thất bại (**Self-Correction** có giới hạn số vòng retry) và luồng tự học thêm few-shot từ phản hồi người dùng.
  - **Hân & Mai:** *(Cập nhật phạm vi nghiệm thu so với kế hoạch ban đầu dự kiến `dbt Semantic Model`)* — Thay thế bằng chuẩn hóa **Business Glossary v1.3** (29 chỉ số, 10 quyết định BA) kết hợp kho **41 ví dụ few-shot đã kiểm duyệt** trên `pgvector` và màn hình Admin duyệt mẫu tự học (`FE #23`).
- **`17/12 – 18/12` (Đo lường Eval & Đóng băng Tính năng):**
  - **Mai:** Chạy tự động bộ đánh giá độ chính xác trên tập câu hỏi mẫu tiếng Việt (Spider-like), xuất báo cáo `eval/results/report.md`.
  - **Hết ngày `18/12` (Feature Freeze):** Ngừng thêm tính năng mới, toàn đội rà soát lỗi biên, an toàn phân quyền và ổn định bản deploy.
- **`19/12 – 21/12` (Đóng gói & Bảo vệ):**
  - **Thành chủ trì cùng cả nhóm:** Hoàn tất 10 Deliverables (`README.md`, `JOURNAL.md`, `WORKLOG.md`, `PROGRESS.md`, `.ai-log/`, `eval/results/report.md`, Live URL), thiết kế Slide Pitch Deck, quay Video Demo (< 5 phút) và bảo vệ ngày **`21/12/2026`**.
