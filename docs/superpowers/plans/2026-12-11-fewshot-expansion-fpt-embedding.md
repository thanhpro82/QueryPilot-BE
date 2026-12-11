# Kế hoạch: chuyển embedding sang cổng FPT và mở rộng kho few-shot (#48)

Thiết kế: `docs/superpowers/specs/2026-12-11-fewshot-expansion-fpt-embedding-design.md`

## Phần 1. Chuyển embedding, không tốn token

- [x] Test `OpenAIEmbedder` gửi `dimensions = 1536` và từ chối vector sai số chiều.
- [x] `OpenAIEmbedder` nhận `transport` để kiểm thử và gửi `dimensions`.
- [x] Đổi mặc định `config.py`, `.env.example` sang `Alibaba:Qwen3.7-Text-Embedding` qua cổng FPT, có test dùng chung key.
- [x] Cập nhật `docs/rag_design.md` mục 2.3 và R-01, `docs/infra_supabase_setup.md`.

## Phần 2. Soạn ví dụ, chỉ dùng dry-run BigQuery

- [ ] Soạn 10 đến 15 ví dụ cho 6 dạng còn thiếu, câu hỏi do người viết. Đã có bản nháp 13 ví dụ ở `docs/reports/issue-48/fewshot-draft.md`, chờ Mai sửa lời.
- [x] Dry-run và chạy thật từng SQL, ghi `dry_run_bytes`, `result_rows`.
- [x] Đối chiếu `sql_policy`, kiểm tra trùng tập đánh giá.
- [ ] Hân rà công thức, chốt định nghĩa GMV.
- [ ] Cập nhật số lượng ví dụ trong `tests/test_rag_integration.py`.

## Phần 3. Nạp và kiểm tra, tốn token cổng FPT

Chỉ làm sau khi PR #39 được merge và đã báo Vũ, Thành.

- [ ] Đổi `.env` sang cổng FPT, chạy `rag_indexer.py --dry-run` để đếm số văn bản cần nhúng.
- [ ] Nhúng lại toàn bộ và nạp lên Supabase, ước tính khoảng 9.000 token.
- [ ] Đo lại ngưỡng điểm trên 51 câu đánh giá, chỉ gọi embedding, khoảng 2.000 token.
- [ ] Kiểm tra hồi quy bằng `scripts/run_question_suite.py` và 16 case Demo của #36.
- [ ] Đóng băng kho ví dụ đến hết buổi demo.
