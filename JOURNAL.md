# 📓 Weekly Journal — QueryPilot (`DATA-01`)

> Nhật ký phát triển theo từng giai đoạn (Sprint): ghi nhận mục tiêu, đầu việc hoàn thành, khó khăn, quyết định kỹ thuật và bài học kinh nghiệm của nhóm.

---

## 🏃‍♂️ Giai đoạn 1 (Kick-off & Foundation): `2026-12-03` → `2026-12-08`

> **Mục tiêu giai đoạn:** Khởi tạo 2 repository (`QueryPilot-BE`, `QueryPilot-FE`), chốt `PRD`, lộ trình 18 ngày (`delivery_plan`), quy trình Spec-Driven + Git Hooks tự động ghi log, hoàn tất các tài liệu hợp đồng kỹ thuật (`architecture_diagram`, `api_spec`, `data_model`, `evaluation_plan`) và dựng luồng dọc đầu tiên (Walking Skeleton).

### 📋 Danh sách Đầu việc Mở màn (Kick-off Tasks)

| Mã | Đầu việc | Phụ trách | Ưu tiên | Trạng thái |
| :--- | :--- | :--- | :--- | :--- |
| **QP-01** | Khởi tạo 2 repo BE/FE, hoàn thiện `PRD.md` và `delivery_plan.md` 18 ngày | Thành (PM) | High | ✅ Done |
| **QP-02** | Thiết lập quy trình Git, luật Vibe Code Spec-Driven & Git Hooks auto-log (`PROGRESS.md`, `.ai-log/`) | Thành (PM) | High | ✅ Done |
| **QP-03** | Khảo sát & chốt Dataset lớn (chốt domain), nạp lên BigQuery & viết `docs/data_model.md` | Mai (QA/Data/RAG) | High | ⏳ To Do |
| **QP-04** | Xây dựng bộ tài liệu BA (`user_stories.md`, `user_journey.md`, `business_glossary.md`) | Hân (BA/Dev) | High | ⏳ To Do |
| **QP-05** | Thiết kế `docs/architecture_diagram.md`, `docs/adr/`, khóa `docs/api_spec.md` & `docs/safety_and_hitl.md` | Vũ (Tech Lead) | High | ⏳ To Do |
| **QP-06** | Viết `docs/evaluation_plan.md` & thiết kế luồng `LlamaIndex` truy xuất schema/few-shot | Mai (QA/Data/RAG) | High | ⏳ To Do |
| **QP-07** | Khởi tạo khung giao diện `QueryPilot-FE` bám theo User Journey & API Spec | Thành (PM/FE) | Medium | ⏳ To Do |

---

### 🎉 Kết quả Đã đạt được (Cập nhật `2026-12-03`)
1. **Khởi tạo hạ tầng quản lý mã nguồn:** Tạo và phân tách rõ ràng 2 repo `QueryPilot-BE` (giữ tài liệu nguồn sự thật duy nhất) và `QueryPilot-FE`.
2. **Định hình phạm vi sản phẩm & tiến độ:** Hoàn thiện `PRD.md` v1.0 (tách bạch P0 Cơ bản trước `14/12` và P1 Nâng cao từ `14/12 – 18/12`) cùng lịch 18 ngày tới `21/12/2026`.
3. **Tự động hóa theo dõi tiến độ:** Cài đặt hệ thống Git Hooks tự động ghi nhận mọi commit vào `PROGRESS.md` và nhật ký AI vào `.ai-log/session.jsonl`.

---

### ⚠️ Khó khăn & Quyết định Quản trị / Kỹ thuật

| Vấn đề / Rủi ro | Giải pháp / Quyết định |
| :--- | :--- |
| Khối lượng dữ liệu phân tích lớn, cần đo chính xác chi phí quét (`bytes scanned`) trước khi chạy SQL | Chuyển tầng Data Warehouse phân tích sang **Google BigQuery** để tận dụng khả năng quét cột tốc độ cao và cơ chế đo dung lượng quét trước khi thực thi. |
| Quỹ thời gian ngắn (18 ngày) với mô hình tách 2 repo dễ bị lệch tài liệu API giữa FE và BE | Tập trung toàn bộ tài liệu gốc vào `QueryPilot-BE/docs/`, áp dụng quy tắc Spec-Driven bắt buộc đọc hợp đồng trước khi code ở cả 2 repo. |
