# #21 · RAG có thật sự giúp QueryPilot không

Báo cáo thí nghiệm so sánh cấu hình truy xuất. Thiết kế chốt trước khi chạy tại `docs/superpowers/specs/2026-12-08-rag-ablation-design.md`.

## 1. Câu hỏi và cách trả lời

Lược đồ chỉ có 7 bảng và 68 cột được phép. Toàn bộ schema kèm mô tả vừa trong một prompt, nên câu hỏi đặt ra là: tầng truy xuất có làm SQL đúng hơn không, hay chỉ thêm bước và thêm lỗi.

Sáu cấu hình chạy trên cùng 51 lượt có đáp án, cùng mô hình, cùng prompt sinh SQL của luồng plan. Mỗi cấu hình chạy 3 lần.

| Cấu hình | Ngữ cảnh | Vai trò |
| :--- | :--- | :--- |
| `full_bare` | 7 bảng, chỉ tên và kiểu cột | Gần với `StaticSchemaRetriever` hiện tại |
| `full` | 7 bảng, kèm mô tả và giá trị mẫu, không ví dụ | **Baseline không RAG** |
| `rag_columns` | Top 15 cột theo embedding, gom bảng, mở rộng khóa và bảng trung gian | Phiên bản 1, đúng thiết kế `rag_design.md` |
| `rag_tables` | Bảng chọn như trên nhưng giữ mọi cột của bảng | Phiên bản 1 rút gọn |
| `rag_columns_fewshot` | `rag_columns` cộng 3 ví dụ mẫu chọn bằng MMR | Phiên bản 2 |
| `full_fewshot` | `full` cộng 3 ví dụ mẫu | Phiên bản 3, chỉ dùng RAG cho ví dụ mẫu |

Mỗi so sánh giữa hai cấu hình chỉ thay một yếu tố:

| So sánh | Yếu tố cần tách |
| :--- | :--- |
| `full_bare` với `full` | Giá trị của mô tả và giá trị mẫu, không cần truy xuất |
| `full` với `rag_columns` | Giá trị của truy xuất schema |
| `rag_columns` với `rag_tables` | Giá trị của bước lọc cột |
| `full` với `full_fewshot` | Giá trị của ví dụ mẫu |
| `rag_columns_fewshot` với `full_fewshot` | Truy xuất schema khi đã có ví dụ mẫu |

## 2. Kết quả

Chạy ngày 09/12/2026 bằng `gemini-3.5-flash-lite` qua gói miễn phí, embedding `text-embedding-3-small`. Hạn mức gói miễn phí đủ cho **lần chạy thứ nhất của cả 6 cấu hình**, 306 lượt. Lần 2 và 3 để đo độ ổn định chạy tiếp khi có hạn mức mới. Số liệu đầy đủ tại `eval/results/ablation-gemini-3.5-flash-lite/summary-run1.md`.

### 2.1. Kết quả cuối, 51 lượt

| Cấu hình | EX | KTC 95% | SQL chạy được | Token vào mỗi lượt | So với `full` | p McNemar |
| :--- | ---: | ---: | ---: | ---: | :--- | ---: |
| `full_bare` | 27/51 = 52,9% | 39,5–65,9% | 88,2% | 3.813 | −7,8 điểm | 0,289 |
| **`full`, baseline không RAG** | **31/51 = 60,8%** | 47,1–73,0% | 96,1% | 7.884 | | |
| `rag_columns`, bản 1 | 15/51 = 29,4% | 18,7–43,0% | 76,5% | 3.067 | **−31,4 điểm** | **< 0,001** |
| `rag_tables` | 25/51 = 49,0% | 35,9–62,3% | 94,1% | 4.983 | −11,8 điểm | 0,180 |
| `rag_columns_fewshot`, bản 2 | 26/51 = 51,0% | 37,7–64,1% | 70,6% | 3.772 | −9,8 điểm | 0,332 |
| **`full_fewshot`, bản 3** | **41/51 = 80,4%** | 67,5–89,0% | 96,1% | 8.589 | **+19,6 điểm** | **0,006** |

Khoảng tin cậy bootstrap của chênh lệch so với `full`: `rag_columns` từ −45,1 đến −19,6 điểm, `full_fewshot` từ +7,8 đến +31,4 điểm. Cả hai không chứa 0.

| Cấu hình | Dễ 15 | Trung bình 16 | Khó 10 | Nối tiếp 10 |
| :--- | ---: | ---: | ---: | ---: |
| `full` | 13 | 7 | 2 | 9 |
| `rag_columns` | 6 | 4 | 0 | 5 |
| `rag_columns_fewshot` | 9 | 8 | 2 | 7 |
| `full_fewshot` | 13 | 14 | 4 | 10 |

### 2.2. Truy xuất

| Cấu hình | Recall bảng | Precision bảng | Recall cột | Precision cột | Context Precision | Lượt thiếu bảng |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| `full` | 1,000 | 0,207 | 1,000 | 0,074 | | 0 |
| `rag_columns` | 0,905 | 0,336 | **0,695** | 0,156 | 0,493 | 6 |
| `rag_tables` | 0,905 | 0,336 | 0,911 | 0,114 | 0,493 | 6 |

Schema RAG tăng gấp đôi precision cột nhưng làm mất 30% số cột cần dùng. Cột bị thiếu nhiều nhất là `created_at`, dùng để lọc kỳ thời gian, và `status`, dùng để loại đơn hủy khi tính doanh thu. Hai cột này có mặt trong hầu hết câu hỏi nhưng câu hỏi hiếm khi nhắc trực tiếp nên điểm cosine thấp. Khi thiếu cột, mô hình hoặc từ chối trả lời, 11 lượt `DENIED`, hoặc viết SQL thiếu điều kiện.

### 2.3. Diễn giải

1. **Truy xuất schema làm SQL kém đi.** Với 68 cột, đưa toàn bộ schema cho kết quả tốt hơn rõ rệt so với chọn cột bằng embedding. Lợi ích duy nhất của truy xuất schema là giảm 61% token đầu vào, không bù được 31 điểm EX bị mất.
2. **Ví dụ mẫu mới là phần có giá trị.** Thêm 3 ví dụ chọn bằng embedding và MMR tăng EX từ 60,8% lên 80,4%, đúng 11 câu baseline sai, chỉ sai thêm 1 câu, chi phí token tăng 9%. Nhóm câu trung bình tăng từ 7 lên 14 trên 16.
3. **Mô tả và giá trị mẫu có ích vừa phải.** `full` hơn `full_bare` 7,8 điểm nhưng chưa có ý nghĩa thống kê với 51 câu.
4. **Bỏ bước lọc cột giúp một phần.** `rag_tables` hơn `rag_columns` 19,6 điểm, nhưng vẫn kém `full` vì 6 lượt thiếu hẳn bảng.
5. **Câu khó vẫn yếu ở mọi cấu hình**, tối đa 4 trên 10. Đây là giới hạn của bước sinh SQL, cần tự sửa lỗi hoặc mô hình mạnh hơn, không phải truy xuất.

### 2.4. Phát hiện phụ cho bộ kiểm tra SQL của Backend

Tỷ lệ SQL qua `sql_policy.validate` hiện tại chỉ từ 0% đến 33%. Riêng `full_fewshot` là 0% vì ví dụ mẫu dùng `COUNTIF`, `SAFE_DIVIDE`, `RANK()` và bảng ngoài 4 bảng được mở, đúng theo công thức chuẩn của từ điển nghiệp vụ. Muốn đưa bản 3 vào sản phẩm, allowlist và danh sách hàm của bộ kiểm tra phải mở rộng trước.

### 2.5. Cỡ mẫu 50 hay 100 câu

Tỷ lệ câu mà hai cấu hình cho kết quả khác nhau lớn nhất là 33%. Với tỷ lệ này, để McNemar phát hiện chênh lệch với alpha 0,05 và power 0,8:

| Chênh lệch EX cần phát hiện | Số câu cần |
| ---: | ---: |
| 20 điểm | 63 |
| 15 điểm | 114 |
| 10 điểm | 260 |
| 5 điểm | 1.045 |

51 câu đủ để thấy các chênh lệch lớn đã gặp, như −31 và +20 điểm. Để so các biến thể gần nhau, ví dụ hai cách chọn ví dụ mẫu chênh 10 điểm, cần khoảng 260 câu. Tăng lên 100 câu chỉ thu hẹp khoảng tin cậy từ khoảng ±13 xuống ±9 điểm, chưa đủ cho mức 10 điểm.

## 3. Ghi chú phương pháp

### 3.1. Tại sao chấm bằng kết quả thực thi

EX so tập kết quả của SQL sinh ra với đáp án chuẩn trên BigQuery thật theo `evaluation_plan.md` mục 2.1. Không so câu chữ SQL vì cùng một câu hỏi có nhiều cách viết đúng. Đáp án nào trả 0 dòng bị loại vì mọi SQL sai trả rỗng cũng khớp, nên câu M03 đổi từ Jeans sang Intimates.

### 3.2. Đo truy xuất tách khỏi sinh SQL

Truy xuất là tất định nên được đo một lần mỗi cấu hình, không tốn token LLM. Nhãn liên quan lấy từ SQL chuẩn: phân giải mọi bí danh và CTE bằng `sqlglot` để ra tập bảng và cột vật lý thật sự được đọc. Nhờ vậy mỗi lượt sai được quy về một trong hai nguyên nhân:
- Ngữ cảnh thiếu bảng hoặc cột cần thiết, lỗi của tầng truy xuất.
- Ngữ cảnh đủ nhưng SQL vẫn sai, lỗi của bước sinh SQL.

### 3.3. Ragas và DeepEval

Hai thư viện này chấm RAG bằng LLM làm giám khảo vì bài toán hỏi đáp văn bản thường không có nhãn liên quan. Bài toán Text-to-SQL có SQL chuẩn nên tính được chính xác cùng khái niệm, không tốn thêm lời gọi LLM và không có phương sai của giám khảo.

| Chỉ số Ragas | Chỉ số DeepEval | Bản tất định trong báo cáo này |
| :--- | :--- | :--- |
| Context Recall | Contextual Recall | Recall cột: cột của SQL chuẩn có trong ngữ cảnh |
| Context Precision | Contextual Precision | Precision có trọng số theo thứ hạng trên danh sách cột truy xuất |
| | Contextual Relevancy | Precision cột: tỷ lệ cột trong ngữ cảnh thực sự được dùng |
| Answer Correctness | | EX |
| Faithfulness | Faithfulness | Chưa áp dụng. Dùng khi chấm lời diễn giải kết quả bằng tiếng Việt |

Ragas hoặc DeepEval phù hợp ở bước sau: chấm lời diễn giải có bám đúng bảng kết quả không, nơi không có đáp án tất định.

### 3.4. Cỡ mẫu 50 hay 100 câu

Với 51 lượt, mỗi lượt bằng khoảng 2 điểm phần trăm. Tại EX 85%, khoảng tin cậy 95% rộng khoảng cộng trừ 10 điểm. Câu hỏi đúng không phải tổng số câu mà là số câu cần để phát hiện một mức chênh lệch đáng quan tâm giữa hai cấu hình. Với so sánh ghép cặp, số này phụ thuộc vào tỷ lệ câu mà hai cấu hình cho kết quả khác nhau. Bảng ở mục 2 tính từ số liệu thật.

## 4. Ghi chú nghiên cứu

### 4.1. Nguyên tắc tối giản

Parsimony, hay dao cạo Occam trong chọn mô hình: khi hai cách giải thích dữ liệu tốt như nhau, chọn cách có ít thành phần hơn. Với pipeline LLM, mỗi bước thêm vào là một nguồn lỗi độc lập. Năm bước, mỗi bước đúng 95%, cho cả chuỗi đúng khoảng 77%. Áp dụng vào dự án:
- Một thành phần chỉ được giữ khi số liệu cho thấy nó tăng EX hoặc giảm chi phí mà không giảm EX.
- Nếu hai cấu hình hòa, chọn cấu hình ít bước hơn.

### 4.2. Data-Intensive Applications

Theo cuốn *Designing Data-Intensive Applications* của Martin Kleppmann, chỉ mục vector là **dữ liệu dẫn xuất**. Nguồn sự thật là văn bản trong `schema_metadata` và `few_shot_examples`, còn embedding tính lại được bất cứ lúc nào. Hệ quả cho thiết kế:
- Phải có đường nhúng lại toàn bộ khi đổi mô hình embedding, và nhúng lại đúng dòng khi Admin sửa metadata qua `areindex`.
- `retriever_version` ghi kèm mỗi lượt để biết kết quả sinh từ phiên bản chỉ mục nào.
- Thêm một kho dẫn xuất là thêm một chỗ có thể lệch với nguồn. Với 85 dòng, chi phí vận hành này cần được bù bằng lợi ích đo được.

### 4.3. Các phương pháp truy xuất và khi nào dùng

| Phương pháp | Cách hoạt động | Khi nào dùng | Với QueryPilot |
| :--- | :--- | :--- | :--- |
| Đưa toàn bộ ngữ cảnh | Không truy xuất, đưa hết vào prompt | Kho nhỏ, vừa cửa sổ ngữ cảnh | 68 cột, khả thi. Là baseline |
| Từ khóa BM25 | Khớp từ theo tần suất | Câu hỏi chứa đúng tên riêng, mã, thuật ngữ | Yếu với câu tiếng Việt hỏi trên tên cột tiếng Anh |
| Dense embedding | Cosine giữa vector câu hỏi và tài liệu | Khớp theo nghĩa, khác ngôn ngữ hoặc khác từ | Cách đang dùng |
| Hybrid và RRF | Gộp thứ hạng BM25 và dense | Kho lớn có cả tên riêng và câu tự nhiên | Chưa cần với 85 dòng |
| Lọc theo metadata | Lọc cứng trước hoặc sau khi tìm | Quyền truy cập, phân vùng, danh sách chặn | Đang dùng cho `is_allowed` và danh sách chặn |
| Rerank bằng cross-encoder | Mô hình thứ hai chấm lại top k | Top k nhiều nhiễu, cần độ chính xác cao | Thêm một bước, chỉ cân nhắc khi recall đủ mà precision thấp |
| MMR | Cân bằng liên quan và đa dạng | Chọn vài ví dụ không trùng nhau | Đang dùng cho few-shot |
| Mở rộng theo đồ thị | Đi theo khóa ngoại để thêm bảng nối | Text-to-SQL nhiều bảng | Đang dùng |
| Viết lại câu hỏi, HyDE | LLM viết lại câu hoặc sinh tài liệu giả rồi mới tìm | Câu hỏi ngắn, mơ hồ | Thêm một lời gọi LLM, trái nguyên tắc tối giản |
| LLM schema linking | LLM tự chọn bảng cột từ danh sách | Lược đồ lớn, hàng trăm bảng | Thêm một lời gọi LLM |
| Truy xuất giá trị | Tìm giá trị ô dữ liệu gần với từ trong câu hỏi | Nhiều giá trị phân loại, tên riêng | Đã thay bằng `sample_values` kèm nhãn tiếng Việt |

Quy tắc chọn: bắt đầu từ cách đơn giản nhất chạy được, đo, chỉ thêm phương pháp khi số liệu chỉ ra đúng chỗ đang hỏng. Recall thấp thì sửa văn bản nhúng hoặc tăng top k. Recall đủ mà EX thấp thì lỗi nằm ở bước sinh SQL, thêm truy xuất không giúp.

## 5. Khuyến nghị

Kết quả đo trên `gemini-3.5-flash-lite`, một lần chạy. Mô hình sản phẩm `gpt-5.4-mini` mạnh hơn nên mức chênh có thể nhỏ hơn, nhưng chiều của kết quả rõ và có ý nghĩa thống kê.

1. **P0 dùng bản 3: đưa toàn bộ schema kèm mô tả và giá trị mẫu, chỉ dùng RAG để chọn 3 ví dụ mẫu.** Đây cũng là pipeline ít bước nhất trong các cấu hình có RAG, đúng nguyên tắc tối giản.
2. **Không đưa truy xuất schema vào luồng P0.** Giữ mã nguồn `rag_columns` cho trường hợp lược đồ lớn lên nhiều lần, khi toàn bộ schema không còn vừa prompt.
3. **Đầu tư vào thư viện ví dụ mẫu thay vì tinh chỉnh truy xuất schema:** tăng từ 28 lên khoảng 60 ví dụ, ưu tiên câu khó, và để BA đối chiếu để đặt `is_verified`.
4. **Mở rộng bộ kiểm tra SQL của Backend** cho đủ 7 bảng và các hàm theo công thức chuẩn trước khi ghép.
5. **Xác nhận trên `gpt-5.4-mini`** với hai cấu hình `full` và `full_fewshot`, một lần chạy, khoảng 0,8 triệu token đầu vào, khi PM đồng ý.

## 6. Giới hạn

- Câu bổ sung và ví dụ mẫu còn trạng thái `draft`, chưa qua đối chiếu công thức của BA.
- Thí nghiệm dùng kho vector trong bộ nhớ với tìm kiếm cosine chính xác. pgvector với HNSW là tìm kiếm gần đúng, với 85 dòng kết quả gần như trùng nhưng chưa đo trên Supabase thật.
- SQL được chạy qua bộ chặn chỉ đọc của thí nghiệm, không qua `sql_policy.validate` của luồng sản phẩm vì allowlist hiện tại chỉ mở 4 bảng. Tỷ lệ qua bộ kiểm tra sản phẩm được ghi riêng.
- Lượt nối tiếp dùng câu độc lập viết sẵn nên không đo khả năng viết lại câu của Planner.
- Một mô hình sinh SQL là `gemini-3.5-flash-lite`, khác mô hình sản phẩm. Một lần chạy nên chưa đo độ ổn định.
- Một mô hình embedding. Kết luận có thể đổi với lược đồ lớn hơn.

## 7. Tái lập

```bash
python -m querypilot.evaluation.run_ablation --out eval/results/ablation-gemini-3.5-flash-lite --include-unverified
python -m querypilot.evaluation.report eval/results/ablation-gemini-3.5-flash-lite 1
```

Cần `LLM_API_KEY` và `GOOGLE_APPLICATION_CREDENTIALS` trong `.env`. Embedding được lưu đệm tại `eval/.cache/`, chạy lại không gọi API embedding. Lần chạy bị ngắt sẽ tiếp tục từ lượt còn thiếu.
