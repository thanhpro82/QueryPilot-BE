# CLAUDE.md — Hướng dẫn cho AI Coding Agent (`QueryPilot-BE`)

Tài liệu này định nghĩa bối cảnh dự án, quy tắc làm việc **Spec-Driven** và các chốt chặn bắt buộc cho mọi AI Agent (Antigravity, Claude Code, Cursor, Codex, Gemini) khi làm việc trên repository **`QueryPilot-BE`**.

---

## 0. QUY TẮC BẮT BUỘC TỰ CHẠY NGAY KHI BẮT ĐẦU & KẾT THÚC TASK

Mỗi khi thành viên mở dự án và giao việc, AI Agent **bắt buộc tự động thực hiện**:
1. **Tự bật Git Hooks (nếu máy mới clone chưa có):** Kiểm tra `.git/hooks/post-commit` và `.git/hooks/pre-push`. Nếu chưa tồn tại, tự động chạy ngay `powershell -ExecutionPolicy Bypass -File scripts\setup_hooks.ps1` (Windows) hoặc `bash scripts/setup_hooks.sh` (macOS/Linux) trước khi làm việc.
2. **Tự tách nhánh mới từ `develop`:** Kiểm tra `git branch --show-current`. Cấm sửa file trực tiếp trên `main` hoặc `develop` (hook `pre-push` sẽ chặn push thẳng 2 nhánh này). Hãy chạy `git checkout develop && git pull origin develop && git checkout -b <feat|fix|docs|test|chore>/<ten-task>`.
3. **Code xong → Ghi `WORKLOG.md` → Mở PR:** Trước khi tạo Pull Request về `develop`, bắt buộc bổ sung dòng kết quả công việc vào `WORKLOG.md` (GitHub Action `pr-governance.yml` sẽ kiểm tra tự động trên PR).

---

## 1. Tổng quan Dự án & Kiến trúc 2 Repo

**QueryPilot (`DATA-01`)** là hệ thống **AI Agent Text-to-SQL Self-Service Analytics** cho dữ liệu doanh nghiệp trên nền **Google BigQuery** và **Supabase**:
- **`QueryPilot-BE` (Repo này):** Backend FastAPI, điều phối Agent bằng LangGraph, truy xuất schema & few-shot trực tiếp trên `pgvector` (Supabase RPC, xem `docs/rag_design.md` §5.1), chuẩn hóa dữ liệu bằng `dbt`, bộ đánh giá `eval/` **và giữ toàn bộ thư mục `docs/` chuẩn (Single Source of Truth) của cả dự án**.
- **`QueryPilot-FE` (Repo giao diện):** Next.js + Recharts + Supabase Auth (`https://github.com/thanhpro82/QueryPilot-FE`).

---

## 2. Nguồn Sự Thật & Quy trình Spec-Driven Bắt buộc

1. **Đọc tài liệu trước khi viết code:**
   - Luôn đọc `docs/PRD.md` và `docs/delivery_plan.md` để nắm phạm vi P0/P1 và phân vai.
   - Khi các file hợp đồng kỹ thuật (`docs/architecture_diagram.md`, `docs/api_spec.md`, `docs/data_model.md`, `docs/safety_and_hitl.md`, `docs/evaluation_plan.md`) được cập nhật, **bắt buộc tuân thủ 100% tên trường JSON, mã lỗi và tên bảng/cột** trong đó. Không tự ý bịa thêm hoặc đổi tên trường API âm thầm.
2. **Quy trình 3 bước cho mỗi tính năng mới (Superpowers Workflow):**
   - **Bước 1 — Brainstorm & Spec:** Trao đổi làm rõ các ca biên và lưu bản thiết kế ngắn vào `docs/superpowers/specs/YYYY-MM-DD-<ten-task>-design.md`.
   - **Bước 2 — Plan:** Lập kế hoạch triển khai từng bước vào `docs/superpowers/plans/YYYY-MM-DD-<ten-task>.md`.
   - **Bước 3 — TDD & Verification:** Viết kiểm thử trước, cài đặt code sạch (Python 3.11+, type hints đầy đủ, pass `ruff` và `pytest`) và chạy kiểm chứng thực tế trước khi tuyên bố hoàn thành.

---

## 3. Các Nguyên tắc An toàn Cốt lõi của Sản phẩm

- **Read-Only Tuyệt đối trên Warehouse:** Mọi câu lệnh SQL do Agent sinh ra để chạy trên BigQuery chỉ được phép là truy vấn đọc dữ liệu (`SELECT` / `WITH`). Tuyệt đối chặn mọi lệnh `INSERT`, `UPDATE`, `DELETE`, `DROP`, `ALTER`, `TRUNCATE`, `CREATE`, `GRANT`.
- **Kiểm soát Chi phí Quét & HITL:** Luôn ước tính dung lượng quét (`dry_run`) trước khi thực thi thật; tuân thủ cổng xác nhận của người dùng (**Human-in-the-Loop**) đối với truy vấn lớn và ghi log truy vấn đầy đủ để theo dõi.
- **Bảo mật:** Không bao giờ commit file `.env`, Service Account JSON key của GCP hay khóa bí mật lên Git.

---

## 4. Tự động Ghi Log Tiến độ & AI Usage — KHÔNG SỬA TAY

Repository này đã cấu hình cơ chế tự động ghi log qua Git Hooks (`scripts/setup_hooks.ps1` / `scripts/setup_hooks.sh`):
- **`PROGRESS.md`:** Được tự động nối thêm dòng mới sau mỗi lệnh `git commit` bởi `scripts/log_progress.py`. **Không chỉnh sửa tay `PROGRESS.md`.**
- **`.ai-log/session.jsonl`:** Được tự động thu thập bởi IDE hooks và `pre-push` hook (`scripts/log_antigravity.py --auto`). Theo `.agents/rules/ai-log-hook.md`:
  - ❌ **KHÔNG** tự gọi `scripts/log_antigravity.py "<summary>"` hoặc `scripts/log_manual.py` từ phía AI.
  - ❌ **KHÔNG** sửa hoặc xóa file trong `.ai-log/`.
  - ❌ **KHÔNG** dùng `--no-verify` để bỏ qua hook khi `git push`.
- **`WORKLOG.md` & `JOURNAL.md`:** Là tài liệu báo cáo tiến độ của nhóm — cập nhật trung thực dựa trên đầu việc và commit thực tế đã hoàn thành.
