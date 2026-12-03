---
description: "AI usage logging và PROGRESS.md là hoàn toàn tự động — KHÔNG gọi script log_* thủ công"
activation: always-on
---

# Tự động Ghi Log Tiến độ & AI Usage

Hệ thống theo dõi của dự án gồm 2 luồng tự động thông qua Git Hooks:

1. **`post-commit` (`scripts/log_progress.py`):** Tự động ghi thêm dòng nhật ký commit (thời gian, thành viên, nhánh, nội dung commit, số file) vào `PROGRESS.md`.
2. **`pre-push` (`scripts/log_antigravity.py --auto` + `scripts/submit_log.py`):** Tự động quét transcript hội thoại AI thuộc về repo này và lưu vào `.ai-log/session.jsonl`.

## Quy tắc bắt buộc cho AI Agent

- ❌ **KHÔNG** tự ý gọi `scripts/log_antigravity.py`, `scripts/log_manual.py` hoặc `scripts/log_progress.py`.
- ❌ **KHÔNG** chỉnh sửa tay hoặc xóa nội dung trong `.ai-log/` và phần danh sách tự sinh trong `PROGRESS.md`.
- ❌ **KHÔNG** dùng cờ `--no-verify` khi chạy `git push`. Nếu hook báo lỗi, hãy thông báo rõ cho người dùng.

## Cài đặt một lần sau khi clone repo

```powershell
# Windows PowerShell
powershell -ExecutionPolicy Bypass -File scripts\setup_hooks.ps1
```

```bash
# Linux / macOS / Git Bash
bash scripts/setup_hooks.sh
```
