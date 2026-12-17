# Evaluation

Mai phụ trách bộ câu hỏi và đánh giá Text-to-SQL theo [docs/evaluation_plan.md](../docs/evaluation_plan.md). Test adapter của issue #5 nằm trong tests/.

## Đo lại đáp án chuẩn trên BigQuery

Ba file SQL dưới đây tái lập số đo dung lượng quét và số dòng ghi tại mục 3.3 của `evaluation_plan.md`. Chạy trong BigQuery console của project `querypilot-data01`, vùng `US`. Tổng dung lượng khoảng 220 MB, nằm trong hạn mức miễn phí.

| File | Mục đích |
| :--- | :--- |
| `dry_run_seed_queries.sql` | 15 đáp án chuẩn, mỗi câu gắn nhãn `seed:<mã>`. Tắt cache rồi chạy cả file một lần |
| `dry_run_seed_summary.sql` | Đọc `INFORMATION_SCHEMA.JOBS_BY_USER`, trả mỗi mã một dòng gồm số byte quét, trạng thái HITL theo ngưỡng và số dòng kết quả |
| `m03_low_stock_distribution.sql` | Phân bố tồn kho theo danh mục tại kho Chicago, căn cứ thu hẹp câu M03 và câu hỏi mở O-03 |

Kết quả đo ngày 05/12/2026: không câu nào lỗi, 14 câu kỳ vọng `completed` dưới 50 MB, M07 quét 127,1 MB và rơi vào `awaiting_approval`. Số byte phụ thuộc snapshot dữ liệu nên cần đo lại sau mỗi lần nạp lại kho.

Các file này dùng khi biên soạn đáp án, không phải bộ chấm tự động. Bộ chấm Execution Accuracy sẽ đọc `eval/datasets/golden_vi.yaml` theo mục 3.1 của kế hoạch đánh giá.
