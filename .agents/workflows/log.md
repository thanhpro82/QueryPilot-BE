---
description: "Ghi log AI thủ công — CHỈ dùng cho công cụ web (ChatGPT, Gemini Web, Claude.ai). KHÔNG dùng cho Antigravity / Claude Code / Cursor."
---

# Ghi log AI thủ công (chỉ dành cho Web Tool)

Antigravity IDE, Claude Code, Cursor, Codex, Copilot, Gemini CLI đã **tự động ghi log** qua IDE hooks và `pre-push` hook (`scripts/log_antigravity.py --auto`). **Không cần** chạy lệnh dưới đây cho các công cụ đó.

Chỉ khi thành viên tra cứu bằng **trình duyệt web** (ChatGPT, Claude Web, Gemini Web...) mới chạy lệnh thủ công trên terminal cá nhân:

```bash
# Git Bash / macOS / Linux
bash scripts/_pyrun.sh scripts/log_manual.py --tool "<ten-tool>" --prompt "<mo-ta-viec>"

# Windows CMD / PowerShell
scripts\_pyrun.cmd scripts\log_manual.py --tool "<ten-tool>" --prompt "<mo-ta-viec>"
```
