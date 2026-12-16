Mô hình sinh SQL `Azure:gpt-5.6-luna`, embedding `Alibaba:Qwen3.7-Text-Embedding`. 110 lượt có đáp án, 3 lần chạy mỗi cấu hình. EX đo tầng sinh SQL với câu hỏi đã viết lại độc lập, câu mơ hồ đánh giá riêng.

### Kết quả cuối

| Cấu hình | EX đa số 3 lần | KTC 95% | EX trung bình 3 lần | SQL chạy được | Qua bộ kiểm tra Backend | Consistency@3 | Token vào TB | Token ra TB | Độ trễ LLM p50 | Độ trễ LLM p95 |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `full` | 67/110 = 60.9% | 51.6–69.5% | 59.1% | 100.0% | 94.2% | 81/110 | 5,349 | 267 | 2.6 s | 5.3 s |
| `full_fewshot` | 88/110 = 80.0% | 71.6–86.4% | 81.2% | 99.7% | 97.9% | 91/109 | 5,963 | 248 | 2.6 s | 3.9 s |

- `full_fewshot` có 1 câu có lượt không trả kết quả: H21.

### So từng câu với baseline `full`

| Cấu hình | Chênh EX | KTC 95% bootstrap | Chỉ cấu hình này đúng | Chỉ baseline đúng | p McNemar | Chênh token vào |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| `full_fewshot` | +19.1 điểm | +10.9 đến +27.3 | 23 | 2 | 0.000 | +11% |

### EX theo mức độ, đa số 3 lần

| Cấu hình | easy (33) | medium (33) | hard (22) | followup (22) |
| :--- | ---: | ---: | ---: | ---: |
| `full` | 30/33 | 15/33 | 6/22 | 16/22 |
| `full_fewshot` | 30/33 | 27/33 | 11/22 | 20/22 |

### Truy xuất, tất định nên đo một lần

| Cấu hình | Recall bảng | Precision bảng | F1 bảng | Recall cột | Precision cột | F1 cột | Context Precision | Lượt thiếu bảng | Số cột TB | Ký tự ngữ cảnh TB |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `full` | 1.000 | 0.196 | 0.322 | 1.000 | 0.070 | 0.131 | — | 0 | 68.0 | 16,678 |
| `full_fewshot` | 1.000 | 0.196 | 0.322 | 1.000 | 0.070 | 0.131 | — | 0 | 68.0 | 18,572 |

### Cỡ mẫu cần để phát hiện chênh lệch

Tỷ lệ cặp bất đồng lớn nhất quan sát được là 22.7%. Số câu cần để McNemar hai phía, alpha 0,05, power 0,8 phát hiện chênh lệch:

| Chênh lệch EX | Số câu cần |
| ---: | ---: |
| 5 điểm | 712 |
| 10 điểm | 177 |
| 15 điểm | 77 |
| 20 điểm | 43 |

### Lượt sai theo cấu hình, đa số 3 lần

- `full` sai 43: E02, E11, E32, F06#1, F09#1, F09#2, F10#1, F10#2, F11#2, H01, H02, H03, H04, H08, H09, H10, H12, H13, H14, H15, H16, H19, H20, H21, H22, M02, M03, M04, M05, M06, M07, M11, M14, M16, M18, M22, M23, M24, M28, M29, M30, M31, M33. Trạng thái: executed 330.
- `full_fewshot` sai 22: E02, E22, E32, F06#1, F09#2, H01, H02, H03, H05, H13, H15, H16, H19, H20, H21, H22, M03, M07, M16, M23, M30, M31. Trạng thái: error 1, executed 329.
