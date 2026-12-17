# 📓 Weekly Journal — QueryPilot (`DATA-01`)

> Nhật ký phát triển theo từng giai đoạn (Sprint): ghi nhận mục tiêu, đầu việc hoàn thành, khó khăn, quyết định kỹ thuật và bài học kinh nghiệm của nhóm.

---

## 🏃‍♂️ Sprint 1 (Foundation, Dataset, Specs & Walking Skeleton): `2026-12-03` → `2026-12-08`

> **Mục tiêu Sprint 1:** Khởi tạo 2 repository (`QueryPilot-BE`, `QueryPilot-FE`), chốt Dataset lớn trên BigQuery, khóa toàn bộ tài liệu BA + Architecture + API Spec + Eval Plan và dựng luồng dọc cơ bản đầu tiên (Walking Skeleton).

### 📋 Kết quả Sprint 1

| Mã | Đầu việc | Phụ trách | Trạng thái |
| :--- | :--- | :--- | :--- |
| **QP-01** | Khởi tạo 2 repo BE/FE, hoàn thiện `PRD.md` và `delivery_plan.md` 18 ngày | Thành (PM) | ✅ Done |
| **QP-02** | Thiết lập quy trình Git, luật Spec-Driven & Git Hooks auto-log (`PROGRESS.md`, `.ai-log/`) | Thành (PM) | ✅ Done |
| **QP-03** | Chốt Dataset `TheLook E-Commerce` (7 bảng, >3,2 triệu dòng), nạp BigQuery & viết `docs/data_model.md` | Mai (QA/Data/RAG) | ✅ Done |
| **QP-04** | Xây dựng bộ tài liệu BA (`user_stories.md`, `user_journey.md`, `business_glossary.md`) | Hân (BA/FE) | ✅ Done |
| **QP-05** | Thiết kế `architecture_diagram.md`, `adr/`, khóa `api_spec.md` & `safety_and_hitl.md` | Vũ (Tech Lead) | ✅ Done |
| **QP-06** | Viết `evaluation_plan.md`, `rag_design.md` & triển khai tầng truy xuất `pgvector` + thí nghiệm RAG ablation | Mai (QA/Data/RAG) | ✅ Done |
| **QP-07** | Dựng khung Next.js + Supabase Auth + Chat + HITL + Admin UI trên `QueryPilot-FE` | Hân (BA/FE) | ✅ Done |

### ⚠️ Quyết định Kỹ thuật nổi bật Sprint 1
- **Chuyển tầng phân tích sang Google BigQuery:** Hỗ trợ `dry_run` đo chính xác `bytes scanned` trước khi thực thi và kiểm soát chi phí quét.
- **Bỏ LlamaIndex, truy xuất `pgvector` trực tiếp qua Supabase PostgREST RPC:** Giảm độ phức tạp phụ thuộc, kiểm soát rõ ràng ngữ cảnh gửi vào LLM và tối ưu độ trễ.

---

## 🚀 Sprint 2 (Complete P0 Core, E2E & Live Deploy): `2026-12-09` → `2026-12-14`

> **Mục tiêu Sprint 2:** Hoàn thiện 100% tính năng P0, kiểm thử E2E xuyên suốt FE ↔ BE ↔ BigQuery, báo cáo giữa kỳ (`10/12`) và triển khai chạy sống trên Internet.

### 🎉 Kết quả Đã đạt được
1. **Hoàn thiện 100% luồng P0 (`Analyst` & `Admin`):**
   - Hỏi đáp đa lượt (giới hạn 8 lượt gần nhất), hỏi lại tối đa 2 vòng khi mơ hồ, bảng kết quả + biểu đồ Recharts + lời giải thích tiếng Việt.
   - Trang Admin đầy đủ: Quản lý Schema (bật/tắt bảng/cột & tự re-embed), Cấu hình ngưỡng (`hitl_threshold_bytes`, `max_bytes_billed`, `low_stock_threshold`), Nhật ký truy vấn lọc theo ngày/email, và Quản lý tài khoản (`/admin/users`).
   - 4 lớp bảo mật chống Prompt Injection & rò rỉ PII (đạt **10/10 PASS** trên bộ kiểm thử injection `ket-qua-injection-gpt-5.6-luna.json`).
2. **Triển khai Online (Hạ tầng dùng gói miễn phí + Chi phí AI tính theo token):**
   - Các dịch vụ hạ tầng đang chạy trong hạn mức miễn phí: FE trên **Vercel Hobby** (`https://query-pilot-fe.vercel.app`), BE trên **Render Free** (`https://querypilot-be.onrender.com`, Singapore), DB/Auth/RAG trên **Supabase Free**, kho dữ liệu **BigQuery** (1 TB quét miễn phí/tháng), ping giữ sống bằng **UptimeRobot Free**.
   - **Chi phí AI tính riêng theo token** qua **FPT AI Gateway** (`Azure:gpt-5.6-luna` & `Alibaba:Qwen3.7-Text-Embedding`, 1536 chiều — chi tiết đơn giá & chi phí thực đo mỗi câu hỏi xem trong bộ Slide `#77`); đã tối ưu **Prompt Caching** (tách ví dụ few-shot ở `#70`) và rút gọn prompt (`#72`).
3. **Kiểm thử E2E & Chuẩn hóa Nghiệp vụ:**
   - Báo cáo giữa kỳ ngày `10/12` hoàn tất đúng hạn.
   - Kiểm thử E2E vòng 2 trên môi trường Online đạt **45/45 PASS** (`docs/reports/issue-36/e2e-vong-2-2026-12-12.md`).
   - Chốt `business_glossary.md` v1.3 (`D-09` GMV, `D-10` `RANK()` giữ hòa hạng) và bộ **41/41 ví dụ few-shot đã kiểm duyệt**.

### ⚠️ Khó khăn & Bài học Sprint 2
| Vấn đề gặp phải | Cách khắc phục |
| :--- | :--- |
| Lỗi `Mất kết nối` trên Vercel do `NEXT_PUBLIC_API_BASE_URL` lưu nhầm dạng Secret | Xóa biến Secret, tạo lại dạng Config và redeploy sạch bundle JS. |
| Lỗi `RetrievalUnavailableError` khi đổi model embedding | Đồng bộ `dimensions=1536` cho `Alibaba:Qwen3.7-Text-Embedding` trên FPT Gateway và re-index toàn bộ 85 schema + 41 few-shot. |
| Chi phí token & lỗi treo lượt chạy khi mạng chập chờn | Áp dụng Prompt Caching (system prompt ổn định), cơ chế khôi phục job và migration `006–008` bảo vệ tính nguyên tử. |

---

## 🏁 Sprint 3 (P1 Advanced, Evaluation, UAT & Final Defense): `2026-12-14` → `2026-12-21`

> **Mục tiêu Sprint 3:** Hoàn thiện các tính năng nâng cao P1, đo lường khách quan theo khung đánh giá 5 trụ cột, nghiệm thu UAT toàn bộ P0 + P1 và đóng gói bảo vệ cuối kỳ.

### 🔄 Tiến độ cập nhật (`2026-12-17`)
- ✅ **SQL Self-Correction (`#61` — PR `#64`, `#66`):** Hệ thống cho phép tối đa 2 vòng sửa. Trong [22 ca kiểm thử](docs/reports/issue-61/ket-qua.md), SQLGlot chuẩn hóa được **2 ca** và model sửa thành công **15/15 ca** ngay vòng đầu. Cả **5/5 ca** vi phạm (email, giá vốn, DELETE, nhiều câu lệnh, cột Admin đã tắt) đều dừng với `ACCESS_DENIED` trước khi gọi model sửa SQL.
- ✅ **Few-shot Tự học có Admin duyệt (`#60` — BE PR `#65` + migration `009`, FE PR `#23`):** Hoàn thiện trọn vẹn cả BE (lọc trùng SQL chuẩn hóa giữ literal, 4 API duyệt/từ chối/bật-tắt, trigger chống vượt quyền ở DB) và màn hình **Admin Duyệt mẫu AI** trên FE (`FE #23`, gồm rollback bật/tắt 1 chạm).
- ✅ **FE P1 Polish, Cảnh báo M16 & Đo lường từng bước (`FE #19–#29`, `BE #67`, `#70–#73`, `#79`):** Đã thêm nút **Tải CSV** (UTF-8 BOM, chống formula injection), nâng cấp Hồ sơ hiển thị Tên + Email, Chuông cảnh báo tồn kho thấp M16 (1 truy vấn BigQuery dưới trần 50 MiB), hiển thị token & thời gian từng bước trong Nhật ký Admin (không lộ PII) và vá lỗi UAT BUG-03/BUG-04/L1/L2.
- ✅ **Đánh giá Benchmark (`#49` — PR `#74`, `#76`):** Hoàn tất 660/660 lượt chính thức trên 110 câu hỏi tiếng Việt đã BA duyệt 100% (`eval/results/report.md`: EX `60,9% → 80,0%`, McNemar `p = 0,00002`, Consistency@3 `83,5%`).
- 🟡 **Còn chờ chốt trước Freeze (`18/12`):** Hoàn tất sign-off biên bản UAT phía BA (`#62` — PR `#80`), cập nhật số đo prompt sản phẩm (`#81`) và đóng gói Release `main` + Bảo vệ (`#63`).
- 📌 **Quyết định phạm vi P1:** Bỏ tầng `dbt Semantic Model` trong phạm vi 18 ngày, thay bằng **Business Glossary v1.3 + 41 Verified Few-shot RAG** để giữ kiến trúc gọn nhẹ và tập trung nguồn lực cho Self-Correction, Self-Learning RAG và Evaluation.
