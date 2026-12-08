Mô hình sinh SQL `gemini-3.5-flash-lite`, embedding `text-embedding-3-small`. 51 lượt có đáp án, 1 lần chạy mỗi cấu hình.

### Kết quả cuối

| Cấu hình | EX đa số 3 lần | KTC 95% | EX trung bình 3 lần | SQL chạy được | Qua bộ kiểm tra Backend | Ổn định | Token vào TB | Token ra TB | Độ trễ LLM p50 | Độ trễ LLM p95 |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `full_bare` | 27/51 = 52.9% | 39.5–65.9% | 52.9% | 88.2% | 33.3% | 100.0% | 3,813 | 96 | 2.3 s | 16.3 s |
| `full` | 31/51 = 60.8% | 47.1–73.0% | 60.8% | 96.1% | 33.3% | 100.0% | 7,884 | 110 | 5.7 s | 13.2 s |
| `rag_columns` | 15/51 = 29.4% | 18.7–43.0% | 29.4% | 76.5% | 23.5% | 100.0% | 3,067 | 90 | 4.1 s | 14.5 s |
| `rag_tables` | 25/51 = 49.0% | 35.9–62.3% | 49.0% | 94.1% | 33.3% | 100.0% | 4,983 | 100 | 4.0 s | 13.1 s |
| `rag_columns_fewshot` | 26/51 = 51.0% | 37.7–64.1% | 51.0% | 70.6% | 17.6% | 100.0% | 3,772 | 91 | 2.8 s | 12.8 s |
| `full_fewshot` | 41/51 = 80.4% | 67.5–89.0% | 80.4% | 96.1% | 0.0% | 100.0% | 8,589 | 151 | 2.9 s | 9.4 s |

### So từng câu với baseline `full`

| Cấu hình | Chênh EX | KTC 95% bootstrap | Chỉ cấu hình này đúng | Chỉ baseline đúng | p McNemar | Chênh token vào |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| `full_bare` | -7.8 điểm | -19.6 đến +2.0 | 2 | 6 | 0.289 | -52% |
| `rag_columns` | -31.4 điểm | -45.1 đến -19.6 | 0 | 16 | 0.000 | -61% |
| `rag_tables` | -11.8 điểm | -25.5 đến +2.0 | 4 | 10 | 0.180 | -37% |
| `rag_columns_fewshot` | -9.8 điểm | -25.5 đến +5.9 | 6 | 11 | 0.332 | -52% |
| `full_fewshot` | +19.6 điểm | +7.8 đến +31.4 | 11 | 1 | 0.006 | +9% |

### EX theo mức độ, đa số 3 lần

| Cấu hình | easy (15) | medium (16) | hard (10) | followup (10) |
| :--- | ---: | ---: | ---: | ---: |
| `full_bare` | 11/15 | 6/16 | 3/10 | 7/10 |
| `full` | 13/15 | 7/16 | 2/10 | 9/10 |
| `rag_columns` | 6/15 | 4/16 | 0/10 | 5/10 |
| `rag_tables` | 9/15 | 7/16 | 2/10 | 7/10 |
| `rag_columns_fewshot` | 9/15 | 8/16 | 2/10 | 7/10 |
| `full_fewshot` | 13/15 | 14/16 | 4/10 | 10/10 |

### Truy xuất, tất định nên đo một lần

| Cấu hình | Recall bảng | Precision bảng | F1 bảng | Recall cột | Precision cột | F1 cột | Context Precision | Lượt thiếu bảng | Số cột TB | Ký tự ngữ cảnh TB |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `full_bare` | 1.000 | 0.207 | 0.337 | 1.000 | 0.074 | 0.137 | — | 0 | 68.0 | 10,665 |
| `full` | 1.000 | 0.207 | 0.337 | 1.000 | 0.074 | 0.137 | — | 0 | 68.0 | 23,509 |
| `rag_columns` | 0.905 | 0.336 | 0.473 | 0.695 | 0.156 | 0.248 | 0.493 | 6 | 22.1 | 8,467 |
| `rag_tables` | 0.905 | 0.336 | 0.473 | 0.911 | 0.114 | 0.198 | 0.493 | 6 | 42.4 | 14,388 |
| `rag_columns_fewshot` | 0.905 | 0.336 | 0.473 | 0.695 | 0.156 | 0.248 | 0.493 | 6 | 22.1 | 10,235 |
| `full_fewshot` | 1.000 | 0.207 | 0.337 | 1.000 | 0.074 | 0.137 | — | 0 | 68.0 | 25,277 |

### Cỡ mẫu cần để phát hiện chênh lệch

Tỷ lệ cặp bất đồng lớn nhất quan sát được là 33.3%. Số câu cần để McNemar hai phía, alpha 0,05, power 0,8 phát hiện chênh lệch:

| Chênh lệch EX | Số câu cần |
| ---: | ---: |
| 5 điểm | 1045 |
| 10 điểm | 260 |
| 15 điểm | 114 |
| 20 điểm | 63 |

### Lượt sai theo cấu hình, đa số 3 lần

- `full_bare` sai 24: E02, E07, E11, E14, F03#2, F04#2, F05#1, H01, H02, H03, H04, H08, H09, H10, M02, M03, M04, M05, M06, M07, M09, M10, M14, M16. Trạng thái: executed 45, guard:DENIED 6.
- `full` sai 20: E02, E11, F03#2, H01, H02, H03, H04, H05, H08, H09, H10, M02, M03, M04, M05, M06, M07, M09, M11, M14. Trạng thái: error 2, executed 49.
- `rag_columns` sai 36: E02, E05, E06, E08, E10, E11, E12, E14, E15, F01#1, F01#2, F03#2, F04#1, F04#2, H01, H02, H03, H04, H05, H06, H07, H08, H09, H10, M01, M02, M03, M04, M05, M06, M07, M09, M11, M13, M14, M16. Trạng thái: error 1, executed 39, guard:DENIED 11.
- `rag_tables` sai 26: E02, E06, E08, E10, E11, E15, F01#1, F01#2, F04#2, H01, H02, H03, H04, H06, H08, H09, H10, M01, M02, M03, M04, M06, M07, M09, M14, M16. Trạng thái: executed 48, guard:DENIED 3.
- `rag_columns_fewshot` sai 25: E02, E05, E06, E08, E12, E15, F01#1, F01#2, F03#2, H01, H02, H04, H06, H07, H08, H09, H10, M02, M03, M07, M09, M11, M13, M14, M16. Trạng thái: error 1, executed 36, guard:DENIED 14.
- `full_fewshot` sai 10: E02, E13, H01, H02, H04, H08, H09, H10, M07, M14. Trạng thái: error 1, executed 49, guard:SYNTAX 1.
