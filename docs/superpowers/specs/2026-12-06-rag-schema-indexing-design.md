# #21 · Nạp schema và few-shot vào pgvector, cài đặt ContextRetriever và SchemaIndexer

Issue #21 hiện thực tầng truy xuất đã thiết kế tại `docs/rag_design.md`. Đầu ra gồm migration Supabase, dữ liệu nạp ban đầu, lớp `ContextRetriever` và `SchemaIndexer` bằng LlamaIndex, bộ test cho sáu cam kết RAG-C01 đến RAG-C06 và một số đồng bộ tài liệu nhỏ.

## Giá trị đã chốt

| Tham số | Giá trị | Căn cứ | Nguồn còn lệch |
| :--- | :--- | :--- | :--- |
| `low_stock_threshold` | `3` | Quyết định PM tại review PR #19, dựa trên số đo O-03 ngày 05/12/2026: ngưỡng 10 đánh dấu 47% sản phẩm kho Chicago, ngưỡng 3 đánh dấu 2%. Đã áp vào `business_glossary.md`, `user_journey.md`, `user_stories.md` | `api_spec.md` còn ghi 10, Vũ nhận đồng bộ tại review PR #17. Đáp án M03 trong `evaluation_plan.md` còn dùng 10 |
| `max_sql_retries` | `2` | Quyết định PM tại comment PR #17: chốt tối đa 2 lần retry trên toàn bộ tài liệu, cân bằng tỷ lệ cứu lỗi với độ trễ dưới 8 giây. Ghi nhận tại `user_journey.md` Q-05 | `data_model.md` mục 6.2 ghi 3, ADR 001 và `architecture_diagram.md` ghi một lần, `user_stories.md` Q-05 còn để mở |

Hai giá trị trên được chọn vì có quyết định của người có thẩm quyền, có link truy vết và quyết định đến sau các tài liệu đang lệch. Ngưỡng tồn kho còn có số đo thực tế làm căn cứ. Issue #21 chỉ sửa `data_model.md`. Các tài liệu còn lệch được báo cho người phụ trách.

## Phạm vi

Trong phạm vi:
- Migration `migrations/003_rag_vector_store.sql` cho `schema_metadata`, `few_shot_examples`, chỉ mục HNSW cosine và hai hàm truy vấn vector.
- Dữ liệu nạp `seeds/schema_metadata.json` gồm 7 dòng bảng, 78 dòng cột và `seeds/few_shot_examples.json` khoảng 25 cặp `curated`.
- Lệnh nạp và nhúng lại `python -m querypilot.rag_seed`.
- `PgVectorContextRetriever`, `FullSchemaRetriever` cho cấu hình C0 và `PgVectorSchemaIndexer`.
- Test RAG-C01 đến RAG-C06, test dữ liệu nạp và script đo độ trễ.
- Đồng bộ `data_model.md` mục 5.3 và 6.2, `docs/README.md`, `rag_design.md` lên 1.2.

Ngoài phạm vi:
- Endpoint `PATCH /admin/schema` và trang quản trị. Vũ gọi `areindex` từ endpoint này.
- Mở rộng allowlist của bộ kiểm tra SQL, là follow-up của review PR #20.
- Bộ 50 câu và bộ chấm EX. Đáp án M03 theo ngưỡng 3 làm ở PR đánh giá riêng.
- Few-shot từ phản hồi người dùng ở P1.

## Quyết định thiết kế

1. **Hợp đồng giữ nguyên.** Import kiểu dữ liệu từ `src/querypilot/retrieval.py` của PR #22, không khai báo lại. Các bước cài đặt cần module này bắt đầu sau khi #22 vào develop.
2. **Truy cập Supabase qua PostgREST.** Dùng `httpx` và service role giống `preview_store.py`, không thêm driver Postgres hay mật khẩu cơ sở dữ liệu. Truy vấn vector chạy trong hai hàm SQL `match_schema_columns` và `match_few_shot_examples`, gọi qua `/rest/v1/rpc`. Câu lệnh trong hàm giữ nguyên câu SQL tại `rag_design.md` mục 4.
3. **LlamaIndex, đã thay thế.** Ngày 09/12/2026 nhóm chốt không dùng LlamaIndex, tầng truy xuất gọi thẳng pgvector, xem `rag_design.md` mục 5.1. Thiết kế ban đầu: hai bộ truy xuất kế thừa `BaseRetriever`, trả `NodeWithScore`. Embedding dùng `OpenAIEmbedding` của LlamaIndex với `text-embedding-3-small`, 1536 chiều theo R-01. Chọn ví dụ bằng `get_top_k_mmr_embeddings` với hệ số 0,7. Không dùng `PGVectorStore`.
4. **Không thêm cột.** Id của dữ liệu nạp là UUID v5 sinh từ `table.column` hoặc từ câu hỏi, nên chạy lại lệnh nạp không tạo bản trùng. Đơn vị bản ghi của bảng nằm trong `description_vi` của dòng bảng. Cột phân vùng suy ra từ việc bảng có cột `created_ym`.
5. **Hai lớp chặn.** Dòng thuộc danh sách chặn tại `rag_design.md` mục 3 được nạp với `is_allowed = false`. Mã nguồn vẫn lọc lại bằng hằng số danh sách chặn ở bước cuối, nên Admin bật lại cờ cũng không làm lộ cột.
6. **Kết quả tái lập được.** Điểm làm tròn 4 chữ số. Bảng sắp theo điểm giảm dần rồi theo tên. Cột có điểm đứng trước, cột mở rộng đứng sau, cùng nhóm thì sắp theo tên. Bảng trung gian chọn theo BFS trên đồ thị khóa ngoại mục 4.1, duyệt cạnh theo đúng thứ tự trong bảng, có điểm 0.
7. **Lỗi.** Thiếu cấu hình, lỗi mạng, lỗi HTTP hoặc phản hồi sai định dạng từ Supabase và dịch vụ embedding đều ném `RetrievalUnavailableError`. Không có bảng nào vượt `min_table_score` thì trả ngữ cảnh rỗng với `low_confidence = true`.
8. **Nhúng lại.** `areindex(schema_id)` nhúng lại đúng dòng đó, kể cả dòng đang bị ẩn để bật lại dùng được ngay. Nếu là dòng bảng thì nhúng lại cả các cột của bảng vì văn bản cột chứa tên nghiệp vụ của bảng. Id không tồn tại ném `LookupError`. Đề xuất cho R-02: lệnh `rag_seed --reembed` nhúng lại toàn bộ khoảng 110 dòng, chi phí không đáng kể, nên không cần cột đánh dấu.
9. **Bộ nhớ đệm.** Vector câu hỏi được lưu LRU 512 mục theo cặp mô hình và câu hỏi, đáp ứng RAG-C06.

## Rủi ro và phụ thuộc

- PR #22 chưa merge thì chưa import được `retrieval.py`.
- Cần service role key của Supabase, quyền chạy migration và API key embedding. Hiện `.env.example` chưa có biến embedding.
- Allowlist của bộ kiểm tra SQL ở PR #20 hẹp hơn danh sách chặn. Ngữ cảnh mới có thể đưa vào cột của `users`, `inventory_items`, `distribution_centers` mà bộ kiểm tra vẫn chặn. Việc nối retriever vào luồng plan cần chờ Vũ mở rộng allowlist hoặc có cờ cấu hình.
- Python máy local là 3.14, CI dùng 3.11. Chạy test bằng môi trường 3.11 nếu LlamaIndex chưa hỗ trợ 3.14.
