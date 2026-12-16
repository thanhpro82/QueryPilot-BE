# BE #60 · Kế hoạch triển khai và nghiệm thu

- [x] Tách [đặc tả #60](../specs/2026-12-14-feedback-review-60.md) từ kế hoạch P1. Chốt docs/api_spec.md cho Hân trước khi triển khai.
- [x] Kiểm thử bộ lọc, trùng SQL, cache, sự cố embedding, phân quyền, danh sách và chuyển trạng thái trong tests/test_few_shot_review.py.
- [x] Bổ sung migration 009, lưu câu độc lập trong snapshot riêng, xét mẫu sau phản hồi, duyệt và tắt mẫu. Chạy Ruff, pytest và kiểm tra indexer bằng python -m querypilot.rag_indexer --dry-run.
- [x] Trên PostgreSQL riêng có pgvector, các role Supabase và schema extensions, chạy migration 002, 003, 009, lặp lại 009 rồi chạy tests/sql/feedback_review.sql. Tệp thử dùng giao dịch rollback.
- [ ] Thành áp dụng migrations/009_feedback_review.sql sau 008 trên môi trường tích hợp **trước** khi triển khai BE và indexer mới. Giữ cấu hình Alibaba:Qwen3.7-Text-Embedding 1536 chiều. Không bắt buộc nạp lại 41 mẫu.
- [ ] Hân và Vũ dùng hai tài khoản kiểm tra câu nối tiếp, đánh giá, email người gửi, duyệt, từ chối, tắt, bật, tải lại khi 409 và Analyst 403. Hỏi câu tương tự rồi kiểm tra ID mẫu được truy xuất.
- [ ] Cùng Mai đo trước và sau duyệt trên cùng cấu hình và dữ liệu bằng python scripts/run_question_suite.py docs/reports/issue-36/bo-100-cau-hoi-test.md --out <thư-mục-riêng>. Lệnh gọi model và BigQuery thật. So sánh ca đổi trạng thái và đối chiếu số liệu từng câu, tắt mẫu nếu làm giảm độ đúng. Không dùng kết quả tìm vector thay cho độ đúng SQL.
