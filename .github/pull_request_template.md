## 📌 Tóm tắt thay đổi
- Mô tả ngắn gọn PR này giải quyết vấn đề gì (liên kết Issue: `Closes #...`)

## 📄 Kiểm chiếu Tài liệu & Spec-Driven
- [ ] Tuân thủ phạm vi trong `docs/PRD.md` và hợp đồng kỹ thuật hiện hành (`api_spec.md` / `data_model.md`)
- [ ] Nếu là tính năng lớn mới: đã có file thiết kế/kế hoạch tại `docs/superpowers/specs/` và `docs/superpowers/plans/`
- [ ] Nếu có thay đổi API hoặc cấu trúc bảng: đã cập nhật tài liệu gốc tại `QueryPilot-BE/docs/` và báo cho phía FE/BE liên quan

## 🧪 Cách kiểm chứng (How to Test)
1. Lệnh chạy test / kiểm tra:
   ```bash
   # Ví dụ: pytest tests/... hoặc câu lệnh chạy thử
   ```
2. Kết quả thực tế:

## ✅ Checklist trước khi Merge
- [ ] Đã cài đặt Git Hooks (`scripts/setup_hooks.ps1` hoặc `.sh`) để tự động cập nhật `PROGRESS.md` & `.ai-log/`
- [ ] Không chứa API key, credentials hay thông tin nhạy cảm cứng trong code
- [ ] Pass toàn bộ linter và test hiện có
- [ ] Đã cập nhật dòng kết quả tương ứng vào `WORKLOG.md` (nếu hoàn tất đầu việc trong ngày)
