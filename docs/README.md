# 📚 Trung tâm Tài liệu Dự án — QueryPilot (DATA-01)

> **AI Agent Text-to-SQL Self-Service Analytics cho Dữ liệu Doanh nghiệp**  
> **Thời gian thực hiện:** `03/12/2026` → `21/12/2026` (18 ngày)  
> **Mô hình 2 Repository:**
> - **Backend & Tài liệu Trung tâm:** [`thanhpro82/QueryPilot-BE`](https://github.com/thanhpro82/QueryPilot-BE)
> - **Frontend Web App:** [`thanhpro82/QueryPilot-FE`](https://github.com/thanhpro82/QueryPilot-FE)

---

## ⚠️ Nguyên tắc "Một Nguồn Sự Thật Duy Nhất" (Single Source of Truth)

Thư mục `docs/` tại repo **`QueryPilot-BE`** là nơi lưu trữ tập trung toàn bộ tài liệu sản phẩm và hợp đồng kỹ thuật của cả dự án để tránh lệch phiên bản giữa FE và BE.

---

## 🗂️ Danh mục Tài liệu & Trạng thái Sở hữu

### 1. Quản trị Sản phẩm & Quy trình Nhóm *(PM — Nguyễn Tuấn Thành)*
- ✅ **[PRD.md](PRD.md)** — Bài toán nghiệp vụ, phân quyền 2 vai trò (`Analyst` / `Admin`), phạm vi P0 (Cơ bản) vs P1 (Nâng cao) vs Cắt bỏ, và tiêu chí nghiệm thu.
- ✅ **[delivery_plan.md](delivery_plan.md)** — Lộ trình đếm ngược 18 ngày (`03/12 → 21/12`), bảng phân vai 4 thành viên và đầu việc mở màn.
- ✅ **[GIT_WORKFLOW.md](GIT_WORKFLOW.md)** — Chiến lược phân nhánh, chuẩn commit, quy trình PR và hướng dẫn bật Git Hooks tự động ghi log.

### 2. Đặc tả Kỹ thuật, Dữ liệu & Kiểm thử *(Bàn giao sau buổi Kick-off Ngày 1–2)*
- ⏳ **`architecture_diagram.md` & `adr/`** *(Phụ trách: **Vũ — Tech Lead**)* — Sơ đồ kiến trúc tổng thể (Mermaid) và các quyết định kiến trúc cốt lõi.
- ⏳ **`api_spec.md` & `safety_and_hitl.md`** *(Phụ trách: **Vũ — Tech Lead**)* — Hợp đồng API giữa FE–BE và quy tắc chặn SQL nguy hiểm / ngưỡng duyệt HITL.
- ⏳ **`data_model.md`** *(Phụ trách: **Hân — BA & Data**)* — Thiết kế các bảng dữ liệu lớn trên BigQuery, `dbt` semantic model và từ điển mô tả bảng/cột tiếng Việt.
- ⏳ **`evaluation_plan.md`** *(Phụ trách: **Mai — QA & RAG**)* — Bộ câu hỏi mẫu tiếng Việt đo Execution Accuracy (Spider-like) và thiết kế truy xuất `LlamaIndex` schema/few-shot.

### 3. Quy trình Spec-Driven cho Từng Tính năng *(Cả nhóm)*
- 📂 `docs/superpowers/specs/` — Thiết kế ngắn (Brainstorming Spec) trước khi code từng ticket mới.
- 📂 `docs/superpowers/plans/` — Kế hoạch triển khai từng bước (TDD Plan) tương ứng.

### 4. Theo dõi Tiến độ & Nhật ký Tự động
- 📈 **[PROGRESS.md](../PROGRESS.md)** — Nhật ký commit tự động sinh bởi `post-commit` git hook.
- 📓 **[JOURNAL.md](../JOURNAL.md)** — Nhật ký tổng kết theo tuần / Sprint.
- 📝 **[WORKLOG.md](../WORKLOG.md)** — Nhật ký công việc hàng ngày của 4 thành viên.
