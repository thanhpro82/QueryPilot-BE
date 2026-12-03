# Cài đặt Git pre-push & post-commit hooks tự động ghi log (Windows PowerShell).
# Chạy 1 lần sau khi clone: powershell -ExecutionPolicy Bypass -File scripts\setup_hooks.ps1

$ErrorActionPreference = 'Stop'
$RepoRoot = Split-Path -Parent $PSScriptRoot
$Utf8NoBom = New-Object System.Text.UTF8Encoding($false)

$HooksDir = Join-Path $RepoRoot '.git\hooks'
if (-not (Test-Path $HooksDir)) {
    New-Item -ItemType Directory -Force -Path $HooksDir | Out-Null
}

# 1. Pre-push hook: quét prompt Antigravity / AI và đồng bộ .ai-log/session.jsonl
$PrePushFile = Join-Path $HooksDir 'pre-push'
$PrePushBody = @"
#!/usr/bin/env bash
bash scripts/_pyrun.sh scripts/log_antigravity.py --auto || true
bash scripts/_pyrun.sh scripts/submit_log.py || true
exit 0
"@.Replace("`r`n", "`n")

[System.IO.File]::WriteAllText($PrePushFile, $PrePushBody, $Utf8NoBom)
Write-Host "[ai-log] Installed .git/hooks/pre-push"

$AiLogDir = Join-Path $RepoRoot '.ai-log'
if (-not (Test-Path $AiLogDir)) { New-Item -ItemType Directory -Path $AiLogDir | Out-Null }
$GitKeep = Join-Path $AiLogDir '.gitkeep'
if (-not (Test-Path $GitKeep)) { New-Item -ItemType File -Path $GitKeep | Out-Null }

# 2. Post-commit hook: tự động ghi lịch sử commit vào PROGRESS.md
$PostCommitFile = Join-Path $HooksDir 'post-commit'
$PostCommitBody = @"
#!/usr/bin/env bash
bash scripts/_pyrun.sh scripts/log_progress.py || true
exit 0
"@.Replace("`r`n", "`n")

[System.IO.File]::WriteAllText($PostCommitFile, $PostCommitBody, $Utf8NoBom)
Write-Host "[progress] Installed .git/hooks/post-commit (auto-updates PROGRESS.md)"
Write-Host "[done] Git hooks ready!"
