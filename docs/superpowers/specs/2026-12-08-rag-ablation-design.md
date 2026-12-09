# #21 · Thí nghiệm kiểm chứng giá trị của RAG

Bổ sung cho `2026-12-06-rag-schema-indexing-design.md`. Sau review ngày 07/12/2026, câu hỏi đặt ra là lược đồ chỉ có 7 bảng có thật sự cần RAG hay không, nên giá trị của RAG cần được chứng minh bằng số liệu. Tài liệu này chốt cách đo trước khi chạy để kết quả không bị chọn lọc sau khi đã thấy số.

## Câu hỏi cần trả lời

1. Với lược đồ 7 bảng, đưa toàn bộ schema vào prompt đã đủ chưa, hay truy xuất schema cho độ chính xác cao hơn.
2. Ví dụ mẫu truy xuất được đóng góp bao nhiêu khi tách riêng khỏi truy xuất schema.
3. Mô tả và giá trị mẫu trong `schema_metadata` đóng góp bao nhiêu khi tách khỏi bước truy xuất.
4. Bước nào trong pipeline có thể bỏ mà không giảm chất lượng.

## Cấu hình so sánh

Mọi cấu hình dùng chung bộ câu hỏi, mô hình `LLM_MODEL`, bộ sinh SQL `PreviewModel.sql` của luồng plan và phạm vi cột được phép theo danh sách chặn tại `rag_design.md` mục 3.

| Mã | Tên | Ngữ cảnh đưa cho mô hình | Vai trò |
| :--- | :--- | :--- | :--- |
| `full_bare` | Full schema, chỉ tên cột | Mọi bảng, cột được phép, chỉ tên và kiểu dữ liệu | Tham chiếu, gần với `StaticSchemaRetriever` hiện tại |
| `full` | Full Schema Prompting | Mọi bảng, cột được phép, kèm mô tả và giá trị mẫu, không ví dụ | **Baseline không RAG**, tương ứng C0 |
| `rag_columns` | Schema RAG theo cột | Top 15 cột, gom bảng, ngưỡng 0,30, mở rộng khóa, `created_ym` và bảng trung gian | Phiên bản 1, đúng thiết kế `rag_design.md`, tương ứng C1 |
| `rag_tables` | Schema RAG theo bảng | Bảng chọn như `rag_columns` nhưng đưa mọi cột được phép của bảng đó | Phiên bản 1 rút gọn, kiểm tra bỏ bước lọc cột |
| `rag_columns_fewshot` | Schema RAG và few-shot | `rag_columns` cộng 3 ví dụ chọn bằng MMR | Phiên bản 2, tương ứng C2 |
| `full_fewshot` | Full schema và few-shot | `full` cộng 3 ví dụ chọn bằng MMR | Phiên bản 3, chỉ dùng RAG cho ví dụ mẫu |

## Bộ câu hỏi

- `eval/datasets/golden_vi.yaml` theo định dạng `evaluation_plan.md` mục 3.1, mở rộng 17 câu hạt giống lên 51 câu: 15 dễ, 16 trung bình, 10 khó, 5 mơ hồ, 5 nối tiếp. Có 51 lượt có đáp án chuẩn.
- Câu bổ sung có `review_status: draft` cho tới khi Hân đối chiếu công thức. Mọi đáp án chuẩn chạy thật trên BigQuery trước khi đưa vào thí nghiệm.
- M03 dùng ngưỡng tồn kho 3 theo quyết định O-03. Với ngưỡng này, Jeans tại kho Chicago trả 0 dòng nên câu đổi sang Intimates, 19 dòng.
- Câu mơ hồ do Planner xử lý, không phụ thuộc tầng truy xuất, nên được báo cáo riêng và không tính vào so sánh cấu hình.
- Lượt 2 của câu nối tiếp dùng câu độc lập viết sẵn trong trường `standalone_vi`. Thí nghiệm này đo tầng truy xuất và bước sinh SQL, nên tách hẳn nhiễu của Planner. Khả năng viết lại câu nối tiếp được đo riêng ở bộ đánh giá đầu cuối.

## Chỉ số

| Nhóm | Chỉ số | Cách tính |
| :--- | :--- | :--- |
| Kết quả cuối | EX | Theo `evaluation_plan.md` mục 2.1, so tập kết quả sau chuẩn hóa |
| Kết quả cuối | Tỷ lệ SQL chạy được | SQL qua bộ chặn của thí nghiệm, `dry_run` và thực thi không lỗi |
| Kết quả cuối | Tỷ lệ qua bộ kiểm tra của Backend | SQL qua `sql_policy.validate` hiện tại, chỉ để thông tin |
| Kết quả cuối | Độ ổn định | Tỷ lệ câu cho cùng kết quả đúng hoặc sai ở cả 3 lần chạy |
| Truy xuất | Recall, Precision, F1 mức bảng | Bảng trong ngữ cảnh so với bảng vật lý của SQL chuẩn |
| Truy xuất | Recall mức cột | Cột vật lý của SQL chuẩn có mặt trong ngữ cảnh |
| Truy xuất | Context Precision kiểu Ragas | Precision có trọng số theo thứ hạng của danh sách cột truy xuất, nhãn liên quan lấy từ SQL chuẩn thay vì LLM chấm |
| Chi phí | Token đầu vào, đầu ra | Lấy từ trường `usage` của API |
| Chi phí | Độ trễ | Thời gian truy xuất và thời gian gọi mô hình |

## Quy tắc thí nghiệm

1. Mỗi cấu hình chạy 3 lần trên mọi câu có đáp án. Đáp án chuẩn chạy một lần mỗi phiên.
2. SQL do mô hình sinh chỉ được chạy khi là đúng một câu `SELECT` hoặc `WITH`, chỉ đọc nguồn `querypilot-data01.thelook_ecommerce_dw`, không chứa cột bị chặn, `dry_run` dưới 209.715.200 byte và job đặt `maximum_bytes_billed` bằng mức này.
3. Thí nghiệm không qua `sql_policy.validate` khi chấm EX vì allowlist hiện tại chỉ mở 4 bảng. Nếu bắt buộc qua bộ kiểm tra này, mọi cấu hình đều sai các câu dùng `users`, `inventory_items`, `distribution_centers`, và thí nghiệm không còn đo được tầng truy xuất. Tỷ lệ qua bộ kiểm tra vẫn được ghi riêng.
4. So sánh hai cấu hình bằng từng câu trên cùng bộ câu hỏi: kiểm định McNemar chính xác trên kết quả đa số của 3 lần chạy, và khoảng tin cậy 95% của chênh lệch EX bằng bootstrap 10.000 lần trên câu hỏi.
5. Kết quả được báo cáo đầy đủ kể cả khi RAG không tốt hơn baseline. Không đổi bộ câu hỏi hay tham số sau khi đã xem kết quả. Nếu cần chỉnh, ghi rõ là lần chạy thứ hai.
6. Kiểm tra rò rỉ trước khi chạy: mọi câu hỏi few-shot có cosine dưới 0,95 với mọi câu hỏi đánh giá.

## Quy tắc quyết định

Theo nguyên tắc tối giản (parsimony), chỉ giữ thành phần nào tăng EX có ý nghĩa thống kê hoặc giảm chi phí mà không giảm EX:
- Nếu `rag_columns` không vượt `full` có ý nghĩa thống kê thì không đưa truy xuất schema vào luồng P0.
- Nếu `full_fewshot` vượt `full` thì giữ RAG cho ví dụ mẫu.
- Nếu `rag_tables` không kém `rag_columns` thì bỏ bước lọc cột.

## Hạ tầng

- Truy xuất trong thí nghiệm dùng `InMemoryRagStore`, tìm kiếm cosine chính xác trên cùng vector và dữ liệu nạp. Với 78 cột và 28 ví dụ, kết quả tương đương chỉ mục HNSW của pgvector.
- Ví dụ few-shot còn `is_verified = false` cho tới khi Hân đối chiếu. Thí nghiệm bật cờ `--include-unverified` và ghi rõ điều này trong báo cáo.
- `SupabaseRagStore` gọi hai hàm RPC của migration 003 qua PostgREST, dùng cùng logic truy xuất. Phần này được test bằng transport giả và kiểm chứng thật khi migration 003 đã chạy trên Supabase.
- Vector của dữ liệu nạp và câu hỏi được lưu đệm tại `eval/.cache/`, không commit, để chạy lại không gọi embedding lần nữa.
