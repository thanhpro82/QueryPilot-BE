#!/usr/bin/env python3
"""
post-commit hook — tự động ghi 1 dòng nhật ký vào PROGRESS.md mỗi khi có commit mới.

- Không bao giờ chặn lệnh commit của lập trình viên: mọi lỗi ngoại lệ đều thoát 0 êm.
- Không dùng `git commit --amend` hay file khóa (lock file) để tránh treo hook.
- Ngăn đệ quy tuyệt đối bằng cấu trúc: nếu commit hiện tại chỉ chạm vào `PROGRESS.md`
  hoặc `.ai-log/`, hook lập tức dừng lại sau đúng 1 nhịp.
"""
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

VN_TZ = timezone(timedelta(hours=7))
PROGRESS_REL_PATH = "PROGRESS.md"


def git(*args: str) -> str:
    try:
        raw = subprocess.check_output(["git", *args], stderr=subprocess.DEVNULL)
        return raw.decode("utf-8", errors="replace").strip()
    except Exception:
        return ""


def main() -> None:
    repo_root_str = git("rev-parse", "--show-toplevel")
    if not repo_root_str:
        sys.exit(0)
    repo_root = Path(repo_root_str)

    changed = git("diff-tree", "--root", "--no-commit-id", "--name-only", "-r", "HEAD").splitlines()
    if not changed:
        sys.exit(0)

    # Dừng ngay nếu đây chính là commit tự sinh cập nhật PROGRESS.md hoặc chỉ chứa .ai-log/
    meaningful = [
        f for f in changed if f != PROGRESS_REL_PATH and not f.startswith(".ai-log/")
    ]
    if not meaningful:
        sys.exit(0)

    subject = git("log", "-1", "--pretty=%s")
    if not subject or "[auto]" in subject:
        sys.exit(0)

    progress_file = repo_root / PROGRESS_REL_PATH
    if not progress_file.exists():
        sys.exit(0)

    short_sha = git("log", "-1", "--pretty=%h")
    author = git("log", "-1", "--pretty=%an")
    branch = git("rev-parse", "--abbrev-ref", "HEAD") or "detached"
    ts = datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M")
    n_files = len(meaningful)

    line = f"- `{ts}` · `{short_sha}` (`{branch}`) **{author}** — {subject} · *{n_files} file(s)*\n"

    with open(progress_file, "a", encoding="utf-8") as f:
        f.write(line)

    subprocess.run(
        ["git", "add", "--", PROGRESS_REL_PATH],
        cwd=repo_root,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    subprocess.run(
        [
            "git",
            "commit",
            "--no-verify",
            "-m",
            "chore(progress): cập nhật PROGRESS.md [auto]",
            "--",
            PROGRESS_REL_PATH,
        ],
        cwd=repo_root,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


if __name__ == "__main__":
    try:
        main()
    except Exception:
        sys.exit(0)
