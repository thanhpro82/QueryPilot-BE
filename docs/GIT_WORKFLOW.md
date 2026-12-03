# 🌿 Git Workflow & Cơ chế Tự động Ghi Log — QueryPilot

Tài liệu này quy định quy trình làm việc nhóm trên Git và cơ chế tự động ghi nhận tiến độ cho cả 2 repository **`QueryPilot-BE`** và **`QueryPilot-FE`**.

---

## 1. BẮT BUỘC Ngay Sau Khi Clone Repo (Chạy 1 lần duy nhất)

Để hệ thống **tự động ghi nhật ký commit vào `PROGRESS.md`** mỗi khi bạn code xong và **tự động thu thập lịch sử làm việc với AI vào `.ai-log/session.jsonl`** mỗi khi `git push`, mọi thành viên bắt buộc chạy lệnh cài đặt Git Hooks ngay sau khi `git clone`:

**Trên Windows (PowerShell):**
```powershell
powershell -ExecutionPolicy Bypass -File scripts\setup_hooks.ps1
```

**Trên macOS / Linux / Git Bash:**
```bash
bash scripts/setup_hooks.sh
```

> Sau khi cài xong:
> - Mỗi lần bạn `git commit`, hook `post-commit` sẽ tự động nối thêm 1 dòng thời gian + người làm + nội dung commit vào `PROGRESS.md` (không sửa tay `PROGRESS.md`).
> - Mỗi lần bạn `git push`, hook `pre-push` sẽ tự động quét và lưu nhật ký prompt AI vào `.ai-log/session.jsonl`.

---

## 2. Chiến lược Phân nhánh (Branching Strategy)

- **`main`** — Nhánh sản phẩm ổn định dùng để deploy và chấm điểm. **Cấm push trực tiếp lên `main`.**
- **`develop`** — Nhánh tích hợp chung của cả nhóm. Mọi tính năng mới đều tách ra từ `develop` và tạo Pull Request gộp ngược về `develop`.
- **`feat/<ten-ngan-gon>`** — Nhánh làm tính năng mới (ví dụ: `feat/langgraph-sql-planner`, `feat/hitl-approval-modal`).
- **`fix/<ten-loi>`** — Nhánh sửa lỗi (ví dụ: `fix/bigquery-dryrun-timeout`).
- **`docs/<ten-tai-lieu>`** — Nhánh viết/cập nhật tài liệu kỹ thuật (ví dụ: `docs/architecture-and-api-spec`).

### Quy trình chuẩn cho mỗi đầu việc (Ticket / Issue)

```bash
# 1. Lấy code mới nhất từ develop
git checkout develop
git pull origin develop

# 2. Tạo nhánh mới theo đúng loại việc
git checkout -b feat/ten-tinh-nang

# 3. Theo quy tắc Spec-Driven (nếu là tính năng mới):
#    Brainstorm -> lưu spec ngắn vào docs/superpowers/specs/ -> lập plan -> viết test & code

# 4. Commit rõ nghĩa (PROGRESS.md sẽ tự động được hook ghi thêm!)
git add <cac-file-thay-doi>
git commit -m "feat(agent): thêm bước kiểm tra câu hỏi mơ hồ"

# 5. Đẩy nhánh lên và mở Pull Request về develop
git push -u origin feat/ten-tinh-nang
```

---

## 3. Quy ước Đặt tên Commit (Conventional Commits)

```text
<type>(<scope>): <mô tả ngắn gọn bằng tiếng Việt hoặc tiếng Anh> (#số-issue-nếu-có)
```

- **`feat`**: Tính năng mới (`feat(rag): tích hợp LlamaIndex truy xuất schema`)
- **`fix`**: Sửa lỗi (`fix(executor): bắt lỗi vượt trần bytes scanned`)
- **`docs`**: Tài liệu (`docs(api): chốt hợp đồng api_spec v1.0`)
- **`test`**: Kiểm thử / Eval (`test(eval): thêm 30 câu hỏi mẫu tiếng Việt`)
- **`refactor`**: Tối ưu cấu trúc code (`refactor(graph): tách node validator riêng`)
- **`chore`**: Cấu hình, thư viện, CI/CD (`chore(ci): thêm github actions chạy ruff & pytest`)

---

## 4. Quy tắc Pull Request & Review Chéo

1. Mỗi PR chỉ giải quyết **1 đầu việc gọn**, điền đầy đủ mẫu `.github/pull_request_template.md`.
2. Phải có ít nhất **1 thành viên khác review** theo vòng phân công trong `docs/delivery_plan.md` trước khi merge.
3. Không được tự ý đổi cấu trúc API hoặc bảng dữ liệu nếu chưa cập nhật tài liệu hợp đồng tại `QueryPilot-BE/docs/`.
4. Sau khi xong việc cuối ngày, thành viên cập nhật ngắn gọn kết quả và link PR/commit vào `WORKLOG.md`.
