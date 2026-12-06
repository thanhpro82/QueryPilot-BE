# Báo cáo nghiệm thu Issue #3 · QueryPilot-BE

Vũ đồng ý với nội dung kiến trúc và hợp đồng API trong buổi bàn giao ngày 04/12/2026. PR #14 đưa bộ đặc tả vào nhánh develop và đang chờ tích hợp.

## Tài liệu bàn giao

- [Bốn sơ đồ kiến trúc, luồng hỏi, audit và trạng thái](so-do.md)
- [Đặc tả kiến trúc gốc](../../architecture_diagram.md)
- [ADR về nền tảng và phân quyền](../../adr/001-tech-stack-and-security.md)
- [Hợp đồng REST/SSE cho Frontend](../../api_spec.md)
- [Chính sách an toàn và duyệt truy vấn](../../safety_and_hitl.md)

## Quyết định chính

- BigQuery là kho truy vấn TheLook. Backend kiểm tra quyền và SQL trước khi dry-run rồi mới cho thực thi.
- Supabase Auth cấp JWT. Supabase Postgres lưu trạng thái hội thoại, checkpoint và audit. pgvector hỗ trợ tìm schema và ví dụ.
- Dưới 50 MiB được chạy thẳng sau khi kiểm tra. Từ 50 đến hết 200 MiB cần duyệt SQL. Trên 200 MiB bị chặn. Giá vốn và thông tin nhận diện thô bị chặn trong chat cho cả hai vai trò.

## Kết quả kiểm tra

| Hạng mục | Kết quả |
|---|---|
| Sơ đồ Mermaid | Ba sơ đồ ban đầu được parser chấp nhận; sơ đồ trạng thái bổ sung đã render bằng Mermaid CLI |
| Ví dụ JSON | Bốn ví dụ đọc được, gồm preview HITL, kết quả có biểu đồ, lỗi phân quyền và audit |
| GitHub Actions | [CI kiểm tra nhánh, tiêu đề PR và WORKLOG.md đã đạt](https://github.com/thanhpro82/QueryPilot-BE/actions/runs/47136607155/job/144360299482) tại bản nghiệm thu đặc tả |
| Kiểm thử dịch vụ | Issue #5 phụ trách kiểm chứng FastAPI, Supabase Auth, audit và BigQuery |

[Theo dõi PR #14](https://github.com/thanhpro82/QueryPilot-BE/pull/14)

[Bài giải thích kiến trúc cho Tech Lead và PO, kèm bốn hình PNG](kien-truc-cho-tech-lead-va-po.md)
