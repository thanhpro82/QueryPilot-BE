# Báo cáo thí nghiệm RAG cho issue 21

Tài liệu ghi lại thí nghiệm so sánh có RAG và không RAG trong bước sinh SQL của QueryPilot. Thiết kế thí nghiệm được chốt trước khi chạy tại `docs/superpowers/specs/2026-12-08-rag-ablation-design.md`.

## 1. Mục tiêu

Lược đồ hiện có 7 bảng và 68 cột được phép. Toàn bộ schema kèm mô tả vừa trong một prompt. Thí nghiệm trả lời các câu hỏi sau:

1. Truy xuất schema có làm SQL đúng hơn so với đưa toàn bộ schema hay không.
2. Ví dụ mẫu truy xuất bằng embedding đóng góp bao nhiêu.
3. Mô tả và giá trị mẫu trong `schema_metadata` đóng góp bao nhiêu.
4. Bước nào trong pipeline có thể bỏ mà không giảm chất lượng.

## 2. Phạm vi công việc đã thực hiện

| Hạng mục | Nội dung | Vị trí |
| :--- | :--- | :--- |
| Dữ liệu nạp | 85 dòng metadata cột, 10 cột bị chặn, giá trị mẫu kèm nhãn tiếng Việt đã kiểm tra trên BigQuery | `seeds/schema_metadata.json`, `seeds/sample_values_check.sql` |
| Ví dụ mẫu | 28 cặp câu hỏi và SQL, đã chạy thử trên BigQuery, chưa qua đối chiếu của BA | `seeds/few_shot_examples.json` |
| Migration | Bảng vector, chỉ mục HNSW, hai hàm RPC truy xuất, bật RLS. Chưa chạy trên Supabase | `migrations/003_rag_vector_store.sql` |
| Bộ truy xuất | Truy xuất cột, gom bảng, mở rộng khóa và bảng trung gian, chọn ví dụ bằng MMR, lưu đệm embedding | `src/querypilot/rag_retriever.py` |
| Bộ câu hỏi | 51 câu: 15 dễ, 16 trung bình, 10 khó, 5 mơ hồ, 5 nối tiếp. 51 lượt có đáp án, mọi đáp án đã chạy trên BigQuery | `eval/datasets/golden_vi.yaml` |
| Bộ chạy thí nghiệm | Chạy nhiều cấu hình, chấm EX, đo truy xuất, kiểm định thống kê, chạy tiếp khi bị ngắt | `src/querypilot/evaluation/` |
| Kiểm thử | 219 test qua, ruff không lỗi | `tests/` |

## 3. Cấu hình so sánh

Sáu cấu hình chạy trên cùng 51 lượt, cùng mô hình và cùng prompt sinh SQL của luồng plan.

| Cấu hình | Ngữ cảnh đưa cho mô hình | Vai trò |
| :--- | :--- | :--- |
| `full_bare` | 7 bảng, chỉ tên và kiểu cột | Gần với `StaticSchemaRetriever` hiện tại |
| `full` | 7 bảng, kèm mô tả và giá trị mẫu, không ví dụ | Baseline không RAG |
| `rag_columns` | Top 15 cột theo embedding, gom bảng, mở rộng khóa và bảng trung gian | Phiên bản 1, theo `rag_design.md` |
| `rag_tables` | Bảng chọn như trên nhưng giữ mọi cột của bảng | Phiên bản 1 bỏ bước lọc cột |
| `rag_columns_fewshot` | `rag_columns` cộng 3 ví dụ mẫu chọn bằng MMR | Phiên bản 2 |
| `full_fewshot` | `full` cộng 3 ví dụ mẫu | Phiên bản 3, chỉ dùng RAG cho ví dụ mẫu |

Mỗi cặp so sánh chỉ khác nhau một yếu tố:

| So sánh | Yếu tố được tách |
| :--- | :--- |
| `full_bare` và `full` | Mô tả và giá trị mẫu |
| `full` và `rag_columns` | Truy xuất schema |
| `rag_columns` và `rag_tables` | Bước lọc cột |
| `full` và `full_fewshot` | Ví dụ mẫu |
| `rag_columns_fewshot` và `full_fewshot` | Truy xuất schema khi đã có ví dụ mẫu |

## 4. Điều kiện chạy

- Ngày chạy: 09/12/2026.
- Mô hình sinh SQL: `gemini-3.5-flash-lite`, gói miễn phí. Mô hình embedding: `text-embedding-3-small`.
- Mỗi cấu hình chạy 3 lần trên 51 lượt, tổng 918 lượt gọi mô hình. Một câu được tính đúng khi đúng ở ít nhất 2 trong 3 lần.
- Lỗi tạm thời của API được chạy lại cho tới khi đủ 3 lần ở mọi lượt.
- Số liệu chi tiết: `eval/results/ablation-gemini-3.5-flash-lite/summary-run3.md`. Kết quả riêng lần chạy 1 tại `summary-run1.md`.

## 5. Kết quả

### 5.1. Độ chính xác thực thi

| Cấu hình | EX đa số 3 lần | KTC 95% | EX trung bình 3 lần | SQL chạy được | Ổn định | Token vào mỗi lượt |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| `full_bare` | 25/51 = 49,0% | 35,9 đến 62,3% | 34,0% | 57,5% | 47,1% | 3.813 |
| `full` | 31/51 = 60,8% | 47,1 đến 73,0% | 60,1% | 96,1% | 86,3% | 7.884 |
| `rag_columns` | 15/51 = 29,4% | 18,7 đến 43,0% | 30,1% | 77,1% | 98,0% | 3.067 |
| `rag_tables` | 25/51 = 49,0% | 35,9 đến 62,3% | 32,7% | 62,1% | 51,0% | 4.983 |
| `rag_columns_fewshot` | 26/51 = 51,0% | 37,7 đến 64,1% | 50,3% | 69,3% | 82,4% | 3.766 |
| `full_fewshot` | 41/51 = 80,4% | 67,5 đến 89,0% | 79,7% | 95,4% | 94,1% | 8.585 |

Ổn định là tỷ lệ câu cho cùng kết quả đúng hoặc sai ở cả 3 lần.

So từng câu với baseline `full`:

| Cấu hình | Chênh EX | KTC 95% bootstrap | Chỉ cấu hình này đúng | Chỉ `full` đúng | p McNemar |
| :--- | ---: | ---: | ---: | ---: | ---: |
| `full_bare` | -11,8 điểm | -23,5 đến -2,0 | 1 | 7 | 0,070 |
| `rag_columns` | -31,4 điểm | -45,1 đến -19,6 | 0 | 16 | dưới 0,001 |
| `rag_tables` | -11,8 điểm | -25,5 đến 0,0 | 3 | 9 | 0,146 |
| `rag_columns_fewshot` | -9,8 điểm | -25,5 đến +3,9 | 5 | 10 | 0,302 |
| `full_fewshot` | +19,6 điểm | +7,8 đến +31,4 | 11 | 1 | 0,006 |

Hai kết luận có ý nghĩa thống kê theo McNemar là `rag_columns` kém `full` và `full_fewshot` hơn `full`. Cả hai giữ nguyên so với lần chạy 1.

Số câu đúng theo mức độ:

| Cấu hình | Dễ, 15 câu | Trung bình, 16 câu | Khó, 10 câu | Nối tiếp, 10 lượt |
| :--- | ---: | ---: | ---: | ---: |
| `full_bare` | 10 | 6 | 2 | 7 |
| `full` | 13 | 6 | 3 | 9 |
| `rag_columns` | 6 | 4 | 0 | 5 |
| `rag_tables` | 9 | 7 | 2 | 7 |
| `rag_columns_fewshot` | 9 | 8 | 2 | 7 |
| `full_fewshot` | 13 | 14 | 4 | 10 |

### 5.2. Chất lượng truy xuất

| Cấu hình | Recall bảng | Precision bảng | Recall cột | Precision cột | Context Precision | Lượt thiếu bảng |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| `full` | 1,000 | 0,207 | 1,000 | 0,074 | | 0 |
| `rag_columns` | 0,905 | 0,336 | 0,695 | 0,156 | 0,493 | 6 |
| `rag_tables` | 0,905 | 0,336 | 0,911 | 0,114 | 0,493 | 6 |

Truy xuất schema tăng gấp đôi precision cột nhưng làm mất khoảng 30% số cột cần dùng. Hai cột bị thiếu nhiều nhất là `created_at`, dùng để lọc kỳ thời gian, và `status`, dùng để loại đơn hủy khi tính doanh thu. Câu hỏi hiếm khi nhắc trực tiếp hai cột này nên điểm cosine thấp. Khi thiếu cột, mô hình từ chối trả lời ở 33 trên 153 lượt gọi hoặc viết SQL thiếu điều kiện.

### 5.3. Nhận định

1. Truy xuất schema làm giảm độ chính xác. Với 68 cột, đưa toàn bộ schema cho kết quả tốt hơn rõ rệt. Truy xuất schema chỉ giảm 61% token đầu vào, không bù được 31,4 điểm EX bị mất.
2. Ví dụ mẫu là thành phần có giá trị. Thêm 3 ví dụ chọn bằng embedding và MMR tăng EX từ 60,8% lên 80,4%, sửa đúng 11 câu baseline sai, sai thêm 1 câu, token tăng 9%. Nhóm câu trung bình tăng từ 6 lên 14 trên 16.
3. Mô tả và giá trị mẫu có ích. `full` hơn `full_bare` 11,8 điểm, p McNemar 0,070, chưa đạt mức 0,05 với 51 câu. Ngoài độ chính xác, mô tả giúp SQL ổn định hơn: `full_bare` chỉ chạy được 57,5% và ổn định 47,1%, `full` đạt 96,1% và 86,3%.
4. Bỏ bước lọc cột cải thiện một phần. `rag_tables` hơn `rag_columns` 19,6 điểm nhưng vẫn kém `full` do 6 lượt thiếu bảng, và kết quả dao động mạnh giữa các lần, ổn định 51,0%.
5. Ví dụ mẫu làm kết quả ổn định hơn: `full_fewshot` ổn định 94,1% so với 86,3% của `full`.
6. Câu khó còn yếu ở mọi cấu hình, tối đa 4 trên 10. Đây là giới hạn của bước sinh SQL, không phải của truy xuất.

### 5.4. Phát hiện liên quan bộ kiểm tra SQL của Backend

Tỷ lệ SQL qua `sql_policy.validate` hiện tại chỉ từ 2,6% đến 33,3%. Cấu hình `full_fewshot` đạt 2,6% vì ví dụ mẫu dùng `COUNTIF`, `SAFE_DIVIDE`, `RANK()` và các bảng ngoài 4 bảng đang được mở, đúng theo công thức của từ điển nghiệp vụ. Muốn đưa phiên bản 3 vào sản phẩm cần mở rộng allowlist bảng và danh sách hàm của bộ kiểm tra trước.

### 5.5. Cỡ mẫu

Tỷ lệ câu mà hai cấu hình cho kết quả khác nhau lớn nhất là 31,4%. Với tỷ lệ này, số câu cần để kiểm định McNemar phát hiện chênh lệch ở alpha 0,05 và power 0,8:

| Chênh lệch EX cần phát hiện | Số câu cần |
| ---: | ---: |
| 20 điểm | 60 |
| 15 điểm | 108 |
| 10 điểm | 244 |
| 5 điểm | 983 |

51 câu đủ để phát hiện các chênh lệch lớn đã quan sát, -31,4 và +19,6 điểm. Để so các biến thể gần nhau, ví dụ chênh 10 điểm, cần khoảng 245 câu. Tăng lên 100 câu chỉ thu hẹp khoảng tin cậy từ khoảng 13 xuống khoảng 9 điểm mỗi phía, chưa đủ cho mức 10 điểm.

## 6. Phương pháp

### 6.1. Chấm bằng kết quả thực thi

EX so tập kết quả của SQL sinh ra với đáp án chuẩn trên BigQuery theo `evaluation_plan.md` mục 2.1. Không so câu chữ SQL vì một câu hỏi có nhiều cách viết đúng. Đáp án trả 0 dòng bị loại vì SQL sai trả rỗng cũng khớp, nên câu M03 đổi từ Jeans sang Intimates.

### 6.2. Đo truy xuất tách khỏi sinh SQL

Truy xuất là tất định nên được đo một lần cho mỗi cấu hình, không tốn lời gọi LLM. Nhãn liên quan lấy từ SQL chuẩn: dùng `sqlglot` phân giải bí danh và CTE để ra tập bảng và cột vật lý thực sự được đọc. Nhờ vậy mỗi lượt sai được quy về một trong hai nguyên nhân: ngữ cảnh thiếu bảng hoặc cột, hoặc ngữ cảnh đủ nhưng bước sinh SQL sai.

### 6.3. Đối chiếu với Ragas và DeepEval

Hai thư viện này dùng LLM làm giám khảo vì bài toán hỏi đáp văn bản thường không có nhãn liên quan. Text-to-SQL có SQL chuẩn nên tính được cùng khái niệm một cách tất định, không tốn thêm lời gọi LLM và không có phương sai của giám khảo.

| Chỉ số Ragas | Chỉ số DeepEval | Cách tính trong báo cáo này |
| :--- | :--- | :--- |
| Context Recall | Contextual Recall | Recall cột: tỷ lệ cột của SQL chuẩn có trong ngữ cảnh |
| Context Precision | Contextual Precision | Precision có trọng số theo thứ hạng trên danh sách cột truy xuất |
| | Contextual Relevancy | Precision cột: tỷ lệ cột trong ngữ cảnh thực sự được dùng |
| Answer Correctness | | EX |
| Faithfulness | Faithfulness | Chưa áp dụng |

Ragas hoặc DeepEval phù hợp ở bước sau: chấm lời diễn giải kết quả bằng tiếng Việt, nơi không có đáp án tất định.

### 6.4. Quy tắc thí nghiệm

- SQL do mô hình sinh chỉ được chạy khi là một câu `SELECT` hoặc `WITH`, chỉ đọc dataset của dự án, không chứa cột bị chặn, `dry_run` dưới 200 MB và job đặt `maximum_bytes_billed` cùng mức.
- Lỗi tạm thời của API được bỏ qua và chạy lại, không tính là câu sai. Khi hết hạn mức theo ngày, bộ chạy dừng và lần sau chạy tiếp từ lượt còn thiếu.
- Kiểm tra rò rỉ trước khi chạy: mọi câu hỏi của ví dụ mẫu có cosine dưới 0,95 với mọi câu hỏi đánh giá.
- Không đổi bộ câu hỏi hay tham số sau khi xem kết quả.

## 7. Cơ sở lựa chọn phương pháp

### 7.1. Nguyên tắc tối giản

Khi hai cách cho kết quả như nhau, chọn cách có ít thành phần hơn. Với pipeline LLM, mỗi bước thêm vào là một nguồn lỗi. Năm bước, mỗi bước đúng 95%, cho cả chuỗi đúng khoảng 77%. Áp dụng vào dự án: một thành phần chỉ được giữ khi số liệu cho thấy nó tăng EX, hoặc giảm chi phí mà không giảm EX.

### 7.2. Chỉ mục vector là dữ liệu dẫn xuất

Theo Designing Data-Intensive Applications của Martin Kleppmann, chỉ mục vector là dữ liệu dẫn xuất. Nguồn sự thật là văn bản trong `schema_metadata` và `few_shot_examples`, embedding có thể tính lại bất cứ lúc nào. Hệ quả cho thiết kế:

- Cần đường nhúng lại toàn bộ khi đổi mô hình embedding, và nhúng lại từng dòng khi Admin sửa metadata.
- Ghi `retriever_version` kèm mỗi lượt để biết kết quả sinh từ phiên bản chỉ mục nào.
- Mỗi kho dẫn xuất là một chỗ có thể lệch với nguồn. Với 85 dòng, chi phí vận hành này cần được bù bằng lợi ích đo được.

### 7.3. Các phương pháp truy xuất

| Phương pháp | Cách hoạt động | Áp dụng cho QueryPilot |
| :--- | :--- | :--- |
| Đưa toàn bộ ngữ cảnh | Không truy xuất | Khả thi với 68 cột, là baseline |
| BM25 | Khớp từ theo tần suất | Yếu với câu tiếng Việt hỏi trên tên cột tiếng Anh |
| Dense embedding | Cosine giữa vector câu hỏi và tài liệu | Đang dùng |
| Hybrid và RRF | Gộp thứ hạng BM25 và dense | Chưa cần với 85 dòng |
| Lọc theo metadata | Lọc cứng trước hoặc sau khi tìm | Đang dùng cho `is_allowed` và danh sách chặn |
| Rerank bằng cross-encoder | Mô hình thứ hai chấm lại top k | Thêm một bước, chỉ cân nhắc khi recall đủ mà precision thấp |
| MMR | Cân bằng liên quan và đa dạng | Đang dùng cho ví dụ mẫu |
| Mở rộng theo khóa ngoại | Thêm bảng nối theo đồ thị khóa | Đang dùng |
| Viết lại câu hỏi, HyDE | LLM viết lại câu trước khi tìm | Thêm một lời gọi LLM, chưa dùng |
| LLM schema linking | LLM tự chọn bảng và cột | Phù hợp lược đồ hàng trăm bảng, chưa dùng |
| Truy xuất giá trị | Tìm giá trị dữ liệu gần với từ trong câu hỏi | Thay bằng `sample_values` kèm nhãn tiếng Việt |

Quy tắc chọn: bắt đầu từ cách đơn giản nhất, đo, chỉ thêm phương pháp khi số liệu chỉ ra chỗ đang hỏng. Recall thấp thì sửa văn bản nhúng hoặc tăng top k. Recall đủ mà EX thấp thì lỗi nằm ở bước sinh SQL.

## 8. Đề xuất

Kết quả đo trên `gemini-3.5-flash-lite`, 3 lần chạy. Mô hình sản phẩm `gpt-5.4-mini` mạnh hơn nên mức chênh có thể nhỏ hơn, nhưng chiều của kết quả rõ và có ý nghĩa thống kê.

1. Luồng P0 dùng phiên bản 3: đưa toàn bộ schema kèm mô tả và giá trị mẫu, chỉ dùng RAG để chọn 3 ví dụ mẫu. Đây cũng là cấu hình ít bước nhất trong các cấu hình có RAG.
2. Không đưa truy xuất schema vào luồng P0. Giữ mã `rag_columns` cho trường hợp lược đồ tăng lên nhiều lần.
3. Mở rộng thư viện ví dụ mẫu từ 28 lên khoảng 60, ưu tiên câu khó, và để BA đối chiếu trước khi đặt `is_verified`.
4. Mở rộng bộ kiểm tra SQL của Backend cho đủ 7 bảng và các hàm theo công thức chuẩn trước khi tích hợp.
5. Xác nhận lại trên `gpt-5.4-mini` với hai cấu hình `full` và `full_fewshot`, một lần chạy, khoảng 0,8 triệu token đầu vào, khi PM đồng ý.

## 9. Giới hạn

- Câu bổ sung và ví dụ mẫu còn trạng thái `draft`, chưa qua đối chiếu công thức của BA.
- Thí nghiệm dùng kho vector trong bộ nhớ với tìm kiếm cosine chính xác. pgvector với HNSW là tìm kiếm gần đúng. Với 85 dòng kết quả gần như trùng nhưng chưa đo trên Supabase.
- SQL không qua `sql_policy.validate` khi chấm EX vì allowlist hiện chỉ mở 4 bảng. Tỷ lệ qua bộ kiểm tra được ghi riêng.
- Lượt nối tiếp dùng câu độc lập viết sẵn nên không đo khả năng viết lại câu của Planner.
- Mô hình sinh SQL khác mô hình sản phẩm.
- Một mô hình embedding. Kết luận có thể thay đổi với lược đồ lớn hơn.

## 10. Việc còn lại

| Việc | Người phụ trách | Trạng thái |
| :--- | :--- | :--- |
| Hoàn tất lần chạy 2 và 3, cập nhật kết quả đa số | Mai | Đã xong |
| Chạy migration 003 trên Supabase | Thành | Chưa làm |
| Viết script nạp dữ liệu và cài đặt `SchemaIndexer.areindex` | Mai | Đã xong, `src/querypilot/rag_indexer.py` |
| Nạp dữ liệu vào pgvector và kiểm chứng `SupabaseRagStore` trên Supabase | Mai | Chờ migration 003, lệnh `python -m querypilot.rag_indexer` |
| Quyết định tích hợp phiên bản 3 vào luồng plan và mở rộng bộ kiểm tra SQL | Vũ | Chưa làm |
| Mở PR về `develop` | Mai | Chưa làm |

## 11. Cách chạy lại

```bash
python -m querypilot.evaluation.run_ablation --out eval/results/ablation-gemini-3.5-flash-lite --include-unverified
python -m querypilot.evaluation.report eval/results/ablation-gemini-3.5-flash-lite 3
```

Cần `LLM_API_KEY` và `GOOGLE_APPLICATION_CREDENTIALS` trong `.env`. Embedding được lưu đệm tại `eval/.cache/` nên chạy lại không gọi API embedding. Lần chạy bị ngắt sẽ tiếp tục từ lượt còn thiếu.
