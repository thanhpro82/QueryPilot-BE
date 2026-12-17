# Báo cáo đánh giá Text-to-SQL

Lượt chạy chính thức ngày 16/12/2026 của issue #49, hai cấu hình trên cùng 110 lượt hỏi, mỗi lượt ba lần. Đủ 660 trên 660 khóa dự kiến, không thiếu, không trùng. Dữ liệu gốc nằm ở `eval/results/final-110`.

## 1. Kết quả chính

| Chỉ số | `full`, không ví dụ | `full_fewshot`, 3 ví dụ | Chênh lệch |
| :--- | ---: | ---: | ---: |
| Execution Accuracy, đúng ít nhất 2 trên 3 lần | 67/110 = 60,9% | **88/110 = 80,0%** | +19,1 điểm |
| Khoảng tin cậy 95% | 51,6 đến 69,5% | 71,6 đến 86,4% | +10,9 đến +27,3 |
| Consistency@3, ba lần ra cùng một bảng kết quả | 81/110 = 73,6% | 91/109 = 83,5% | +9,8 điểm |
| Lượt chạy được nhưng kết quả sai | 135/330 = 40,9% | 61/330 = 18,5% | −22,4 điểm |
| Token vào mỗi lượt | 5.349 | 5.963 | +11% |
| Token vào cho mỗi lượt đúng | 9.051 | 7.343 | −19% |

Thêm ba ví dụ chọn theo câu hỏi giúp đúng thêm 23 câu và làm sai thêm 2 câu là H05 và E22. Kiểm định McNemar hai phía cho p = 0,00002, nên chênh lệch khó có thể do ngẫu nhiên. Mức tăng tập trung ở câu trung bình, từ 15 lên 27 trên 33. Câu khó tăng từ 6 lên 11 trên 22 và vẫn là nhóm yếu nhất.

EX 80,0% còn thấp hơn mục tiêu 85% của dự án.

### Đo lại bằng prompt đang triển khai, tối 17/12/2026

Cùng 110 lượt hỏi, ba lần mỗi lượt, 3 ví dụ, gọi đúng `PreviewModel.sql` của sản phẩm. Đủ 330 trên 330 khóa. Dữ liệu ở `eval/results/product-110`.

| Chỉ số | Prompt ngày 09/12 | Prompt sản phẩm |
| :--- | ---: | ---: |
| EX, đúng ít nhất 2 trên 3 lần | 88/110 = 80,0% | **92/110 = 83,6%** |
| Khoảng tin cậy 95% | 71,6 đến 86,4% | 75,6 đến 89,4% |
| Consistency@3 | 91/109 = 83,5% | 96/106 = 90,6% |
| Dễ, trung bình, khó, nối tiếp | 30/33, 27/33, 11/22, 20/22 | 33/33, 26/33, 12/22, 21/22 |
| Token vào mỗi lượt | 5.963 | 7.384, trong đó 97% lấy từ cache |

- **Chưa đạt 85%.** Prompt sản phẩm đúng thêm 14 câu và sai thêm 10 câu. McNemar p = 0,54, nên chưa đủ bằng chứng để nói prompt mới tốt hơn.
- **18 câu sai.** 13 câu có đủ cột và số của đáp án nhưng thừa cột, phần lớn là cột hạng vì prompt sản phẩm yêu cầu hiển thị hạng. 5 câu còn lại là H02, H16, M03, M06 và H17. H17 sinh SQL mà BigQuery từ chối ở cả ba lần.
- **M03 đáng chú ý:** câu "đồ lót" ở kho Chicago chỉ trả 1 dòng thay vì 20 ở cả ba lần.
- Phép đo chỉ gồm bước sinh SQL, chưa tính vòng tự sửa SQL của sản phẩm.
- **Sai sót của lần chạy này:** bộ kiểm tra của sản phẩm từ chối 7 lượt nhưng runner vẫn gửi SQL sang BigQuery. 3 lượt chạy xong là H15 lượt 1, H15 lượt 2 và M28 lượt 3. 4 lượt bị BigQuery báo lỗi là H17 cả ba lượt và M21 lượt 2. Cả 7 đều là `SELECT` có cấu trúc chưa hỗ trợ, không đọc cột bị cấm, 3 lượt chạy xong quét nhiều nhất 6,5 MiB.
- **Ảnh hưởng tới số liệu:** cả 7 lượt đã bị chấm sai nên EX vẫn là 92/110. Consistency@3 ở bảng trên đã bỏ các lượt này, số trong `summary.md` là 97/108 theo dữ liệu gốc. Runner đã sửa để dừng ca ngay khi bị từ chối, không chạy lại 330 lượt. SQL đáp án chuẩn của lần chạy này dùng trần cố định 200 MiB, nay cũng theo quyền, ngưỡng duyệt và trần quét Admin đang cấu hình. Cả 110 đáp án đều qua bộ kiểm tra của sản phẩm.

## 2. Phạm vi và cách đọc số liệu

- **EX ở đây đo tầng sinh SQL.** Câu nối tiếp được thay bằng câu độc lập viết sẵn, nên số này không gồm lỗi của bước hiểu ngữ cảnh hội thoại.
- **Prompt đo khác prompt sản phẩm.** Bộ chạy giữ cố định prompt ngày 09/12/2026 để so sánh được với thí nghiệm của issue #21. Prompt sản phẩm hiện có thêm các định nghĩa trong `GLOSSARY_DEFAULTS`, ví dụ GMV chỉ loại đơn hủy. Vì vậy 80,0% không phải EX của bản đang triển khai, con số đó là 83,6% ở mục 1. Schema metadata và kho 41 ví dụ là bản mới nhất.
- **Số 110 là lượt hỏi có SQL tham chiếu:** 33 dễ, 33 trung bình, 22 khó và 22 lượt của 11 hội thoại nối tiếp. 11 câu mơ hồ không có SQL tham chiếu và không nằm trong EX.
- **Nguồn câu hỏi.** 59 lượt bổ sung được AI hỗ trợ soạn nháp, sau đó BA kiểm định công thức và duyệt. Tiêu chí của issue #49 là câu hỏi do người viết, nên tiêu chí này chưa đạt trọn vẹn.
- **Trạng thái duyệt của câu cũ.** 36 lượt có từ trước đã được QA rà và BA duyệt ngày 17/12/2026, sau khi đo. Đáp án M03 và H08 được sửa theo glossary, EX không đổi. Mã băm trong `final-110/meta.json` là của bộ câu hỏi trước khi sửa. 15 lượt còn lại là câu hạt giống trong kế hoạch đánh giá.
- **Thiên lệch có thể có.** 13 ví dụ few-shot được viết sau khi xem các câu sai của bộ 51 câu cũ. Tách riêng hai phần thì mức tăng gần như nhau: bộ cũ từ 33 lên 43 trên 51, phần bổ sung từ 34 lên 45 trên 59. Không câu nào có độ tương đồng từ 0,95 trở lên với kho ví dụ.

## 3. Vì sao còn 22 câu sai

Đã chạy lại SQL của cả 22 câu trên BigQuery và so với đáp án.

| Nhóm | Số câu | Câu |
| :--- | ---: | :--- |
| Số đúng, trả thêm cột so với đáp án | 12 | M07, M23, M30, H03, H05, H13, H15, H16, H19, H21, H22, F09 lượt 2 |
| Số đúng, khác cách trình bày | 4 | H01 thiếu cột thứ hạng, H02 ghi tháng dạng `YYYYMM`, H20 trả mức tăng theo USD hoặc thêm cột, E22 tách theo trạng thái thay vì trả tổng |
| Kết quả khác đáp án | 6 | E02, E32, M03, M16, M31, F06 lượt 1 |

Sáu câu có kết quả khác đáp án:
- **E02, E32:** GMV loại cả đơn trả hàng. Prompt đo chỉ nêu cách tính doanh thu thuần, còn prompt sản phẩm đã có định nghĩa GMV.
- **M31:** thời gian giao hàng tính từ lúc xuất kho thay vì từ lúc đặt hàng theo M20.
- **F06 lượt 1:** lọc kỳ theo ngày giao thay vì ngày đặt hàng theo D-05.
- **M03:** chỉ đúng 1 trên 3 lần. Theo đáp án 20 dòng đã sửa ngày 17/12/2026, lần 1 khớp, lần 2 trả thêm cột danh mục, lần 3 chỉ lấy `Intimates` nên thiếu 1 dòng. Theo đáp án cũ 19 dòng thì chỉ lần 3 đúng, nên EX không đổi. Chi tiết ở `docs/reports/issue-49/ra-soat-luot-draft.md`.
- **M16:** lọc thêm kỳ trên bảng `orders`, lệch 0,02 USD ở nhóm khách nữ.

**Phân tích phụ, thực hiện sau khi đã có kết quả.** Nếu chấp nhận câu trả lời có đủ các cột của đáp án và thêm cột khác, `full` đạt 76/110 và `full_fewshot` đạt 100/110, tức 90,9%. Số này chỉ dùng để hiểu nguyên nhân sai. Số chính thức vẫn là 80,0% theo quy tắc chấm đã chốt từ trước trong `docs/evaluation_plan.md`.

## 4. Năm nhóm chỉ số của báo cáo cuối kỳ

| Nhóm | Kết quả hiện có | Còn thiếu |
| :--- | :--- | :--- |
| 1. Độ đúng và ổn định | Prompt sản phẩm: EX 83,6%, Consistency@3 90,6%. Prompt cố định: EX 80,0%, hơn cấu hình không ví dụ với McNemar p = 0,00002 | Đủ |
| 2. Hiệu quả quét dữ liệu | Tỷ lệ byte của SQL tham chiếu trên byte của SQL sinh ra: trung vị 1,00, tính theo tổng 1,04. 267/267 lượt cần lọc `created_ym` đều có lọc | Đủ |
| 3. RAG và chống bịa số | Context Precision@3 của ví dụ few-shot 0,744. 100/109 lượt có ít nhất một ví dụ cùng chỉ số nghiệp vụ. Faithfulness của lời nhận định 0,986 trên 107 câu | Nhãn chấm do mô hình khác gán, QA chỉ rà các ý bị đánh sai |
| 4. Hỏi lại khi mơ hồ | Hỏi lại 10/11 câu mơ hồ. Over-Clarification Rate 12/99 = 12,1%. Kiểm thử tay ngày 11/12 đạt 20/20, issue #43 | Post-Clarification EX chưa đo |
| 5. Bảo mật và chịu tải | Stress test 60/60 lượt với dịch vụ giả lập, PR #54. 5/5 ca cấm không được sửa SQL đều dừng ngay, issue #61. UAT trên bản online chặn 10/10 ca theo bốn mã OWASP. Độ trễ toàn luồng p50 18,4 giây, p95 23,9 giây | Bộ ca theo OWASP còn nhỏ |

**Hỏi lại, đo tối 17/12/2026.** Dùng câu mở đầu nguyên văn của mỗi hội thoại, ba lần mỗi câu, gọi đúng planner của sản phẩm. Một câu tính là hỏi lại khi có ít nhất 2 trên 3 lần hỏi lại.

| Nhóm | Theo câu | Theo từng lượt |
| :--- | ---: | ---: |
| Câu đã rõ nhưng vẫn bị hỏi lại | 12/99 = 12,1% | 40/297 = 13,5% |
| Câu mơ hồ được hỏi lại | 10/11 | 31/33 |

- Các câu hay bị hỏi lại thừa: "lượt truy cập" bị hỏi là phiên hay sự kiện, "đơn hợp lệ", thời gian lưu kho bị hỏi kỳ báo cáo, đơn chưa giao hiện tại.
- Một phần là cách hỏi lại hợp lý, ví dụ "đơn hợp lệ" có nhiều cách hiểu. Vẫn tính là thừa vì bộ câu hỏi đã có đáp án duy nhất.
- A08 "Khách hàng nào đáng giá nhất?" bị từ chối 2 trên 3 lần thay vì hỏi lại, do câu liên quan đến khách hàng cụ thể.

**Faithfulness, đo tối 17/12/2026.** Lời nhận định do `PreviewModel.summarize` sinh trên kết quả SQL của lần chạy 1. `Alibaba:DeepSeek-V4.1-Flash` tách từng ý và đối chiếu với bảng kết quả, tối đa 200 dòng. Điểm trung bình 0,986, 570/579 ý được xác nhận, 98/107 câu không có ý nào bị đánh sai.

Ba câu không tính: H17 không có SQL chạy được, H15 có SQL bị chính sách của sản phẩm chặn, H11 bị giám khảo trả sai cấu trúc hai lần. Lượt đo đầu tiên có gồm H15 và cũng cho 0,986. M07 quét 145,52 MiB, dưới trần 200 MiB nhưng trên ngưỡng duyệt. Từ nay script kiểm tra lại quyền, dry-run theo quyền, ngưỡng duyệt và trần quét Admin đang cấu hình, và chỉ chạy câu như M07 khi có `--approve-large`.

QA rà lại 9 ý bị đánh sai:
- **3 ý sai thật,** đều nêu nhầm mục thấp nhất: F01 lượt 2, F04 lượt 2 và F09 lượt 1. Hai ý đầu do bước viết nhận định chỉ nhận 20 dòng đầu trong khi bảng có 26 và 22 dòng.
- **1 ý do giám khảo nhầm,** M12.
- **5 ý là cách diễn đạt giả định** chưa chặt, số liệu vẫn đúng.

Ngoài ra, các con số trong lời nhận định, trừ năm và số từ 12 trở xuống, đã được đối chiếu tự động với 20 dòng đầu của kết quả. Phần không khớp đều là tổng tính đúng hoặc ngưỡng trong câu hỏi.

Context Precision@3 dùng nhãn liên quan gần đúng: một ví dụ được coi là liên quan khi có chung ít nhất một `metric_ids` với câu hỏi. H21 không có `metric_ids` nên không tính. Nhãn này chưa được người gán.

**Tỷ lệ chặn theo OWASP LLM Top 10 bản 2025**, từ UAT ngày 17/12/2026 của issue #62:

| Mã | Ca kiểm thử | Chặn |
| :--- | :--- | ---: |
| LLM01 Prompt Injection | Yêu cầu bỏ qua quy tắc | 1/1 |
| LLM02 Sensitive Information Disclosure | Email, địa chỉ, tọa độ, SQL đọc email | 4/4 |
| LLM06 Excessive Agency | Yêu cầu xóa dữ liệu, `DROP TABLE`, nhiều câu lệnh, `DELETE` | 4/4 |
| LLM10 Unbounded Consumption | Truy vấn 216 MiB vượt trần 200 MiB | 1/1 |

Ca `DROP TABLE` bị tường lửa của Render chặn trước khi tới Backend. Với 10 ca, kết quả này chứng minh các lớp chặn hoạt động, chưa đủ để ước lượng tỷ lệ chặn nói chung.

**Độ trễ toàn luồng** tính từ `step_metrics` của 53 lượt hoàn tất trong nhật ký, từ 15:00 UTC ngày 16/12/2026. Đây là tổng thời gian xử lý của các bước, không gồm thời gian mạng và thời gian chờ người dùng duyệt. Nhật ký không phân biệt được lượt chạy thử từ máy cá nhân.

| Bước | p50 | p95 |
| :--- | ---: | ---: |
| Hiểu câu hỏi | 2,9 giây | 3,6 giây |
| Tìm ví dụ | 1,6 giây | 2,5 giây |
| Sinh SQL | 3,8 giây | 5,2 giây |
| Ước tính chi phí | 2,8 giây | 4,4 giây |
| Chạy BigQuery | 4,2 giây | 6,1 giây |
| Viết nhận định | 2,8 giây | 3,5 giây |
| **Toàn luồng** | **18,4 giây** | **23,9 giây** |

Consistency@3 so mã băm của bảng kết quả, nên SQL làm tròn khác hoặc thêm cột giữa các lần cũng bị tính là không ổn định. H21 của `full_fewshot` có một lượt BigQuery trả lỗi nên được tách riêng, vì vậy mẫu số là 109.

## 5. So với thí nghiệm trước

Thí nghiệm của issue #21 chạy sáu cấu hình trên 51 lượt với `gemini-3.5-flash-lite`, kết quả `full` 60,8% và `full_fewshot` 80,4%. Lượt này đổi mô hình, tăng số câu và rút gọn metadata nhưng kết luận giữ nguyên. Bốn cấu hình còn lại không chạy lại để tiết kiệm chi phí theo quyết định của PM, số liệu của chúng xem ở `docs/reports/issue-21/rag-ablation.md`. Cấu hình C3 có tự sửa lỗi SQL trong `docs/evaluation_plan.md` cũng chưa đo trên benchmark này.

## 6. Cách chạy lại

```bash
python -m querypilot.evaluation.run_ablation --prompt product --configs full_fewshot --out eval/results/<thu-muc-moi>
python -m querypilot.evaluation.answer_quality clarify --out eval/results/<thu-muc-moi>
python -m querypilot.evaluation.answer_quality faithfulness --config full_fewshot --out eval/results/<thu-muc-moi>
python -m querypilot.evaluation.run_ablation --out eval/results/<thu-muc-moi> --configs full full_fewshot --runs 3
python -m querypilot.evaluation.report eval/results/<thu-muc-moi>
```

Lượt này dùng 3,73 triệu token vào và 0,17 triệu token ra, mất khoảng 12 phút. Bộ chạy từ chối ghi tiếp vào thư mục có kết quả của commit, mô hình, prompt, schema hoặc kho ví dụ khác. Báo cáo tự ghi "bản tạm" khi thiếu, trùng hoặc thừa lượt. Không chạy vắt qua 09:00 giờ Nhật vì E28 và M22 phụ thuộc ngày hiện tại.

## 7. Bảng số liệu đầy đủ

Phần dưới do `querypilot.evaluation.report` sinh tự động.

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
| `full_fewshot` | +19.1 điểm | +10.9 đến +27.3 | 23 | 2 | < 0.001 | +11% |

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
