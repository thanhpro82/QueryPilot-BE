---
description: "BẮT BUỘC: Tự động cài Git Hooks khi mới clone, làm việc trên nhánh riêng và ghi WORKLOG.md sau khi xong task"
activation: always-on
---

# Quy trình Tự động Cài Hooks, Tách Nhánh & Ghi Worklog (Mandatory Workflow)

Mọi AI Coding Agent (Antigravity, Claude Code, Cursor, Codex, Gemini, Copilot) khi bắt đầu hoặc kết thúc một đầu việc trong dự án này **BẮT BUỘC thực hiện tự động 4 bước sau** mà không cần người dùng nhắc lại:

## Bước 0 — Tự động Kiểm tra & Cài đặt Git Hooks (Chạy ngầm ngay khi vào dự án)
Trước khi thực hiện thao tác code/commit đầu tiên, hãy kiểm tra xem cả 2 file `.git/hooks/post-commit` và `.git/hooks/pre-push` đã tồn tại trong repo chưa:
- Nếu **chưa tồn tại** (do thành viên vừa `git clone` repo về máy mới), AI **tự động chạy ngay lệnh cài đặt**:
  - Trên Windows: `powershell -ExecutionPolicy Bypass -File scripts\setup_hooks.ps1`
  - Trên macOS / Linux / Git Bash: `bash scripts/setup_hooks.sh`

## Bước 1 — Cấm Làm Việc Trực Tiếp Trên `main` hoặc `develop`
Trước khi chỉnh sửa hoặc tạo file mới cho bất kỳ task nào:
1. Kiểm tra nhánh hiện tại bằng `git branch --show-current`.
2. Nếu đang đứng ở `main` hoặc `develop`, **bắt buộc chuyển sang nhánh mới** tách từ `develop`:
   ```bash
   git checkout develop
   git pull origin develop
   git checkout -b <feat|fix|docs|test|refactor|chore>/<ten-ngan-gon>
   ```
   *(Lưu ý: `pre-push` hook sẽ chặn cứng mọi lệnh `git push` trực tiếp lên `main` và `develop`).*

## Bước 2 — Code & Kiểm Chứng Xong → Bắt Buộc Ghi `WORKLOG.md`
Sau khi hoàn thành code/tài liệu và chạy kiểm chứng thành công, **trước khi tạo commit cuối để mở Pull Request**:
- Bắt buộc cập nhật thêm dòng báo cáo công việc thực tế vào bảng ngày hôm đó trong **`WORKLOG.md`** (Ngày | Thành viên | Công việc & mã `#Issue` | Trạng thái | Đầu ra / Bằng chứng | Thời lượng ước tính).
- Nếu đầu việc chốt một cột mốc tuần/Sprint quan trọng, cập nhật thêm tóm tắt vào `JOURNAL.md` (tại repo `QueryPilot-BE`).
- *(GitHub Actions trên Pull Request sẽ tự động báo đỏ nếu PR vào `develop` quên cập nhật `WORKLOG.md`).*

## Bước 3 — Push Nhánh & Mở Pull Request Chuẩn
1. Commit theo định dạng Conventional Commits (`feat(scope): ...`, `docs(scope): ...`, `fix(scope): ...`). Hook `post-commit` sẽ tự động ghi nhận vào `PROGRESS.md`.
2. Đẩy nhánh lên GitHub (`git push -u origin <ten-nhanh>`) và mở Pull Request gộp vào nhánh **`develop`** kèm `Closes #<số-issue>` (nếu PR hoàn tất Issue đó) để PM theo dõi tiến độ tự động trên GitHub.
