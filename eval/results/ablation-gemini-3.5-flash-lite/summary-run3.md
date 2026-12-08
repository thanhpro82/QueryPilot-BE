Mô hình sinh SQL `gemini-3.5-flash-lite`, embedding `text-embedding-3-small`. 51 lượt có đáp án, 3 lần chạy mỗi cấu hình.

### Kết quả cuối

| Cấu hình | EX đa số 3 lần | KTC 95% | EX trung bình 3 lần | SQL chạy được | Qua bộ kiểm tra Backend | Ổn định | Token vào TB | Token ra TB | Độ trễ LLM p50 | Độ trễ LLM p95 |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `full_bare` | 25/51 = 49.0% | 35.9–62.3% | 34.0% | 57.5% | 22.2% | 47.1% | 3,813 | 98 | 4.4 s | 22.6 s |
| `full` | 31/51 = 60.8% | 47.1–73.0% | 60.1% | 96.1% | 33.3% | 86.3% | 7,884 | 109 | 6.5 s | 21.1 s |
| `rag_columns` | 15/51 = 29.4% | 18.7–43.0% | 30.1% | 77.1% | 23.5% | 98.0% | 3,067 | 88 | 5.9 s | 19.1 s |
| `rag_tables` | 25/51 = 49.0% | 35.9–62.3% | 32.7% | 62.1% | 22.2% | 51.0% | 4,983 | 100 | 8.0 s | 36.0 s |
| `rag_columns_fewshot` | 26/51 = 51.0% | 37.7–64.1% | 50.3% | 69.3% | 17.6% | 82.4% | 3,766 | 88 | 5.0 s | 15.6 s |
| `full_fewshot` | 41/51 = 80.4% | 67.5–89.0% | 79.7% | 95.4% | 2.6% | 94.1% | 8,585 | 150 | 7.7 s | 20.7 s |

### So từng câu với baseline `full`

| Cấu hình | Chênh EX | KTC 95% bootstrap | Chỉ cấu hình này đúng | Chỉ baseline đúng | p McNemar | Chênh token vào |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| `full_bare` | -11.8 điểm | -23.5 đến -2.0 | 1 | 7 | 0.070 | -52% |
| `rag_columns` | -31.4 điểm | -45.1 đến -19.6 | 0 | 16 | 0.000 | -61% |
| `rag_tables` | -11.8 điểm | -25.5 đến +0.0 | 3 | 9 | 0.146 | -37% |
| `rag_columns_fewshot` | -9.8 điểm | -25.5 đến +3.9 | 5 | 10 | 0.302 | -52% |
| `full_fewshot` | +19.6 điểm | +7.8 đến +31.4 | 11 | 1 | 0.006 | +9% |

### EX theo mức độ, đa số 3 lần

| Cấu hình | easy (15) | medium (16) | hard (10) | followup (10) |
| :--- | ---: | ---: | ---: | ---: |
| `full_bare` | 10/15 | 6/16 | 2/10 | 7/10 |
| `full` | 13/15 | 6/16 | 3/10 | 9/10 |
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

Tỷ lệ cặp bất đồng lớn nhất quan sát được là 31.4%. Số câu cần để McNemar hai phía, alpha 0,05, power 0,8 phát hiện chênh lệch:

| Chênh lệch EX | Số câu cần |
| ---: | ---: |
| 5 điểm | 983 |
| 10 điểm | 244 |
| 15 điểm | 108 |
| 20 điểm | 60 |

### Lượt sai theo cấu hình, đa số 3 lần

- `full_bare` sai 26: E02, E07, E08, E11, E14, F03#2, F04#2, F05#1, H01, H02, H03, H04, H06, H08, H09, H10, M02, M03, M04, M05, M06, M07, M09, M10, M14, M16. Trạng thái: error 53, executed 88, guard:DENIED 12.
- `full` sai 20: E02, E11, F03#2, H01, H02, H03, H04, H08, H09, H10, M02, M03, M04, M05, M06, M07, M09, M11, M14, M16. Trạng thái: error 6, executed 147.
- `rag_columns` sai 36: E02, E05, E06, E08, E10, E11, E12, E14, E15, F01#1, F01#2, F03#2, F04#1, F04#2, H01, H02, H03, H04, H05, H06, H07, H08, H09, H10, M01, M02, M03, M04, M05, M06, M07, M09, M11, M13, M14, M16. Trạng thái: error 2, executed 118, guard:DENIED 33.
- `rag_tables` sai 26: E02, E06, E08, E10, E11, E15, F01#1, F01#2, F04#2, H01, H02, H03, H04, H06, H08, H09, H10, M01, M02, M03, M04, M06, M07, M09, M14, M16. Trạng thái: error 52, executed 95, guard:DENIED 6.
- `rag_columns_fewshot` sai 25: E02, E05, E06, E08, E12, E15, F01#2, F03#2, F04#1, H01, H02, H04, H06, H07, H08, H09, H10, M02, M03, M07, M09, M11, M13, M14, M16. Trạng thái: error 4, executed 106, guard:DENIED 43.
- `full_fewshot` sai 10: E02, E13, H01, H02, H04, H08, H09, H10, M07, M14. Trạng thái: error 5, executed 146, guard:SYNTAX 2.
