#!/usr/bin/env bash
# Cài đặt Git pre-push & post-commit hooks tự động ghi log (macOS / Linux / Git Bash).
# Chạy 1 lần sau khi clone: bash scripts/setup_hooks.sh
set -e

mkdir -p .git/hooks

cat > ".git/hooks/pre-push" <<'EOF'
#!/usr/bin/env bash
bash scripts/_pyrun.sh scripts/log_antigravity.py --auto || true
bash scripts/_pyrun.sh scripts/submit_log.py || true
exit 0
EOF

chmod +x ".git/hooks/pre-push"
chmod +x scripts/_pyrun.sh 2>/dev/null || true
mkdir -p .ai-log
touch .ai-log/.gitkeep
echo "[ai-log] Installed .git/hooks/pre-push"

cat > ".git/hooks/post-commit" <<'EOF'
#!/usr/bin/env bash
bash scripts/_pyrun.sh scripts/log_progress.py || true
exit 0
EOF

chmod +x ".git/hooks/post-commit"
echo "[progress] Installed .git/hooks/post-commit (auto-updates PROGRESS.md)"
echo "[done] Git hooks ready!"
