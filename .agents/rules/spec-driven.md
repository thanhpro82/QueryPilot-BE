---
description: "Quy tắc phát triển Spec-Driven và các chốt chặn an toàn bắt buộc của QueryPilot"
activation: always-on
---

# Spec-Driven Development & Data Safety Rules

1. **Đọc Spec trước khi Code:** Trước khi tạo hoặc sửa endpoint, agent node hay bảng dữ liệu, bắt buộc kiểm tra tài liệu trong `docs/` (`PRD.md` và các spec kỹ thuật `api_spec.md`, `data_model.md`, `safety_and_hitl.md` khi đã ban hành). Không tự ý lệch chuẩn hợp đồng giữa `QueryPilot-BE` và `QueryPilot-FE`.
2. **Brainstorm → Spec → Plan → TDD:** Khi triển khai một tính năng mới không tầm thường, hãy thống nhất thiết kế ngắn vào `docs/superpowers/specs/`, lập kế hoạch vào `docs/superpowers/plans/`, viết test kiểm chứng và đảm bảo toàn bộ test xanh trước khi hoàn tất.
3. **Chốt chặn An toàn BigQuery:**
   - Tuyệt đối không thực thi câu lệnh SQL nào khác ngoài truy vấn chỉ đọc (`SELECT` / `WITH`).
   - Mọi truy vấn sinh bởi AI phải qua bước kiểm tra hợp lệ và ước tính dung lượng quét (`dry_run`) trước khi chạy thật.
   - Không bao giờ lưu khóa bí mật hoặc file JSON Service Account vào mã nguồn.
