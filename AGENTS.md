# AGENTS.md — Quy tắc Chung cho Toàn bộ AI Coding Agents (`QueryPilot-BE`)

Mọi AI Agent làm việc trong repository này (Antigravity, Claude Code, Cursor, Codex, Copilot) đều tuân thủ hướng dẫn chi tiết tại **[CLAUDE.md](CLAUDE.md)** và các quy tắc trong `.agents/rules/`:

1. **Tự động Cài Git Hooks & Tách Nhánh khi vào dự án:** Ngay đầu phiên làm việc, nếu chưa có `.git/hooks/post-commit` hoặc `.git/hooks/pre-push` thì tự chạy `scripts/setup_hooks.ps1` (Windows) hoặc `scripts/setup_hooks.sh` (macOS/Linux); luôn tạo nhánh mới từ `develop` trước khi sửa file.
2. **Bám sát Spec trung tâm (`docs/`):** Đọc `docs/PRD.md`, `docs/delivery_plan.md` và các file đặc tả kỹ thuật trong `docs/` trước khi thiết kế hoặc sửa code.
3. **Làm việc theo nhịp Spec-Driven & Ghi `WORKLOG.md`:** Tính năng mới đi theo trình tự *Brainstorm → Spec → Plan → Test & Code → Kiểm chứng → Ghi kết quả vào `WORKLOG.md` → Mở Pull Request về `develop`*.
4. **An toàn SQL & Dữ liệu:** Chỉ cho phép truy vấn đọc (`SELECT`), bắt buộc kiểm tra chi phí quét (`bytes scanned`) và cổng duyệt HITL theo quy định của dự án; không bao giờ đưa credentials/keys vào Git.
5. **Tôn trọng cơ chế Auto-Log:** Không sửa tay `PROGRESS.md` hay `.ai-log/`; không gọi thủ công các script trong `scripts/log_*.py`; không bypass Git hooks bằng `--no-verify`.
