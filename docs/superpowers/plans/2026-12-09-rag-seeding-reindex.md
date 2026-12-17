# Kế hoạch hoàn tất issue 21: nạp dữ liệu vector và nhúng lại theo dòng

Bổ sung cho `2026-12-08-rag-ablation.md`. Thí nghiệm so sánh đã xong. Phần còn thiếu theo đầu việc của issue 21 là bộ nạp dữ liệu vào Supabase và cài đặt `SchemaIndexer.areindex`.

## Đối chiếu đầu việc

| Đầu việc trong issue | Trạng thái trước kế hoạch này |
| :--- | :--- |
| Migration bảng vector, chỉ mục HNSW | Có `migrations/003_rag_vector_store.sql`, chưa chạy trên Supabase |
| Bộ nạp dữ liệu ban đầu | Có dữ liệu trong `seeds/`, chưa có script ghi vào Supabase |
| `ContextRetriever.aretrieve` | Có `RagContextRetriever` với `SupabaseRagStore` |
| `SchemaIndexer.areindex` | Mới có giao diện trong `retrieval.py`, chưa có cài đặt |
| Kiểm thử RAG-C01 đến RAG-C06 | Có trong `tests/test_rag_retriever.py` |
| Đồng bộ `data_model.md` | Đã cập nhật `COUNTIF` và `low_stock_threshold`. `max_sql_retries` giữ nguyên chờ Q-05 |

## Thiết kế

- Module `src/querypilot/rag_indexer.py`.
- Khóa chính của mỗi dòng nạp là UUID v5 tính từ `table_name` và `column_name`, hoặc từ mã ví dụ như `FS01`. Chạy lại script ghi đè đúng dòng cũ, không sinh bản trùng.
- Ghi bằng PostgREST `POST` kèm `on_conflict=id` và `Prefer: resolution=merge-duplicates`, dùng service role như `SupabaseRagStore`.
- Văn bản nhúng dùng chung `embedding_text` với bộ truy xuất. Ví dụ mẫu nhúng theo `question_vi`.
- Embedding đi qua `CachedEmbedder` với tệp đệm `eval/.cache/embeddings.json`. Văn bản không đổi thì không gọi API.
- Ví dụ mẫu nạp với `is_verified = false`. Hàm `match_few_shot_examples` chỉ trả ví dụ đã xác thực, nên luồng sản phẩm chưa dùng ví dụ cho tới khi BA đối chiếu.
- `SupabaseSchemaIndexer.areindex(schema_id)` đọc dòng theo `id`, đọc thêm dòng bảng khi là dòng cột, tính lại embedding, cập nhật `embedding` và `updated_at`. Không tìm thấy dòng thì ném `LookupError`. Lỗi hạ tầng ném `RetrievalUnavailableError`.
- Lệnh `python -m querypilot.rag_indexer --dry-run` chỉ in số dòng và số văn bản chưa có trong tệp đệm, không ghi Supabase.

## Các bước

1. Viết test với transport giả: mã UUID ổn định, nội dung gửi lên đúng định dạng, `areindex` đọc đúng dòng bảng và cập nhật đúng dòng, lỗi được ánh xạ.
2. Cài đặt module cho test qua.
3. Chạy `ruff` và `pytest`.
4. Chạy `--dry-run` để xác nhận không cần gọi API embedding.
5. Sau khi Thành chạy migration 003: chạy lệnh nạp thật và gọi thử `RagContextRetriever` với `SupabaseRagStore`.
