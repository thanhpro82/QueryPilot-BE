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
