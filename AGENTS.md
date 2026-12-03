# AGENTS.md — Quy tắc Chung cho Toàn bộ AI Coding Agents (`QueryPilot-BE`)

Mọi AI Agent làm việc trong repository này (Antigravity, Claude Code, Cursor, Codex, Copilot) đều tuân thủ hướng dẫn chi tiết tại **[CLAUDE.md](CLAUDE.md)** và các quy tắc trong `.agents/rules/`:

1. **Bám sát Spec trung tâm (`docs/`):** Đọc `docs/PRD.md`, `docs/delivery_plan.md` và các file đặc tả kỹ thuật trong `docs/` trước khi thiết kế hoặc sửa code.
2. **Làm việc theo nhịp Spec-Driven:** Tính năng mới đi theo trình tự *Brainstorm → lưu Spec tại `docs/superpowers/specs/` → lưu Plan tại `docs/superpowers/plans/` → viết Test & Code → Kiểm chứng thực tế*.
3. **An toàn SQL & Dữ liệu:** Chỉ cho phép truy vấn đọc (`SELECT`), bắt buộc kiểm tra chi phí quét (`bytes scanned`) và cổng duyệt HITL theo quy định của dự án; không bao giờ đưa credentials/keys vào Git.
4. **Tôn trọng cơ chế Auto-Log:** Không sửa tay `PROGRESS.md` hay `.ai-log/`; không gọi thủ công các script trong `scripts/log_*.py`; không bypass Git hooks bằng `--no-verify`.
