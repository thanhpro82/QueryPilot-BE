Mô hình sinh SQL `Azure:gpt-5.6-luna`, embedding `Alibaba:Qwen3.7-Text-Embedding`. 110 lượt có đáp án, 3 lần chạy mỗi cấu hình. EX đo tầng sinh SQL với câu hỏi đã viết lại độc lập, câu mơ hồ đánh giá riêng.

### Kết quả cuối

| Cấu hình | EX đa số 3 lần | KTC 95% | EX trung bình 3 lần | SQL chạy được | Qua bộ kiểm tra Backend | Consistency@3 | Token vào TB | Token ra TB | Độ trễ LLM p50 | Độ trễ LLM p95 |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `full_fewshot` | 92/110 = 83.6% | 75.6–89.4% | 82.7% | 98.8% | 97.9% | 97/108 | 7,384 | 282 | 3.2 s | 6.0 s |

- `full_fewshot` có 2 câu có lượt không trả kết quả: H17, M21.

### EX theo mức độ, đa số 3 lần

| Cấu hình | easy (33) | medium (33) | hard (22) | followup (22) |
| :--- | ---: | ---: | ---: | ---: |
| `full_fewshot` | 33/33 | 26/33 | 12/22 | 21/22 |

### Truy xuất, tất định nên đo một lần

| Cấu hình | Recall bảng | Precision bảng | F1 bảng | Recall cột | Precision cột | F1 cột | Context Precision | Lượt thiếu bảng | Số cột TB | Ký tự ngữ cảnh TB |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `full_fewshot` | 1.000 | 0.196 | 0.322 | 1.000 | 0.070 | 0.131 | — | 0 | 68.0 | 18,572 |

### Lượt sai theo cấu hình, đa số 3 lần

- `full_fewshot` sai 18: F11#2, H02, H07, H10, H14, H15, H16, H17, H20, H21, H22, M03, M06, M17, M21, M22, M31, M32. Trạng thái: error 4, executed 326.
