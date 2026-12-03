#!/usr/bin/env bash
# Cài đặt Git pre-push (chặn push thẳng main/develop + AI log) & post-commit (PROGRESS.md).
# Chạy tự động bởi AI Agent hoặc chạy tay 1 lần sau khi clone: bash scripts/setup_hooks.sh
set -e

mkdir -p .git/hooks

cat > ".git/hooks/pre-push" <<'EOF'
#!/usr/bin/env bash
if [ "${ALLOW_DIRECT_PUSH:-0}" != "1" ]; then
  while read -r local_ref local_sha remote_ref remote_sha; do
    if [ "$remote_ref" = "refs/heads/main" ] || [ "$remote_ref" = "refs/heads/develop" ]; then
      echo "[workflow-guard] CHAN PUSH TRUC TIEP len '$remote_ref'!" >&2
      echo "[workflow-guard] Hay tach nhanh moi tu 'develop' (git checkout -b feat/ten-task) va mo Pull Request." >&2
      exit 1
    fi
  done
fi
bash scripts/_pyrun.sh scripts/log_antigravity.py --auto || true
bash scripts/_pyrun.sh scripts/submit_log.py || true
exit 0
EOF

chmod +x ".git/hooks/pre-push"
chmod +x scripts/_pyrun.sh 2>/dev/null || true
mkdir -p .ai-log
touch .ai-log/.gitkeep
echo "[workflow + ai-log] Installed .git/hooks/pre-push (blocks direct push to main/develop)"

cat > ".git/hooks/post-commit" <<'EOF'
#!/usr/bin/env bash
bash scripts/_pyrun.sh scripts/log_progress.py || true
exit 0
EOF

chmod +x ".git/hooks/post-commit"
echo "[progress] Installed .git/hooks/post-commit (auto-updates PROGRESS.md)"
echo "[done] Git hooks ready!"
