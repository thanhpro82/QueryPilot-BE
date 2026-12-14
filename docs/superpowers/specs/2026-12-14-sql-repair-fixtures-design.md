# Bộ SQL hỏng cố ý cho #61

## Mục đích
Bộ test hiện có không đo được Recovery Rate của SQL Self-Correction, vì lần chạy 110 câu gần nhất không có câu nào lỗi kỹ thuật. Bộ này cung cấp các ca lỗi có chủ đích để kiểm thử vòng `repair_sql` và đo tỷ lệ tự cứu lỗi.

## Nội dung
- `eval/datasets/sql_repair_cases.yaml`: 22 ca, mỗi ca có câu hỏi, SQL hỏng, tầng bắt lỗi kỳ vọng, cờ `repairable` và SQL đã sửa đúng.
- `tests/test_sql_repair_fixtures.py`: kiểm tra ngoại tuyến từng ca bị bắt đúng tầng và SQL sửa qua `sql_policy`.
- `scripts/check_repair_fixtures.py`: đối chiếu với BigQuery dry run, không quét dữ liệu.

## Phân nhóm
| Nhóm | Tầng bắt lỗi | Được sửa lại |
|---|---|---|
| syntax | `InvalidQuery` | có |
| unknown_column và structure | `PolicyDenied` loại `unsupported` | có, theo đề xuất trên #60 chờ PM chốt |
| bigquery_semantic | BigQuery dry run 400 | có |
| must_not_retry | `PolicyDenied` loại `sensitive`, `write`, `disabled` | không, dừng ngay |

## Giả định cần PM chốt
Nhóm unknown_column và structure chỉ được sửa lại nếu PM đồng ý đề xuất của Vũ trên #60. Nếu không, đổi `repairable` của các ca này thành false, test ở `test_repairable_flag_follows_the_safety_rule` sẽ chỉ ra chỗ cần sửa.

## Cách dùng để đo Recovery Rate
Cho từng ca `repairable` đi qua vòng tự sửa với SQL hỏng làm đầu vào và đếm số ca cho ra SQL qua đủ `sql_policy` và dry run. Với nhóm `must_not_retry` kỳ vọng 0 lần retry.
