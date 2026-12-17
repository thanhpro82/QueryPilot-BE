# Kế hoạch thí nghiệm kiểm chứng RAG #21

Thiết kế tại `docs/superpowers/specs/2026-12-08-rag-ablation-design.md`. Làm trên nhánh `feat/rag-schema-indexing`, chưa mở PR.

## 1. Dữ liệu nạp

1. `seeds/schema_metadata.json`: 7 dòng bảng và 78 dòng cột sinh từ `data_model.md` mục 3.3. Mười cột trong danh sách chặn có `is_allowed = false`.
2. `seeds/sample_values_check.sql`: `SELECT DISTINCT` cho các cột phân loại. Chạy trên BigQuery, ghi giá trị thật kèm nhãn tiếng Việt theo `business_glossary.md` mục 4 vào `sample_values`.
3. `seeds/few_shot_examples.json`: khoảng 25 cặp theo `business_glossary.md` mục 7, không trùng câu đánh giá. Mỗi SQL qua dry-run và chạy thật một lần.
4. `tests/test_rag_seed_data.py`: số dòng, danh sách chặn, SQL parse được, nguồn đầy đủ, `tables_used` khớp SQL.

## 2. Tầng truy xuất

1. `migrations/003_rag_vector_store.sql`: hai bảng, hai chỉ mục HNSW, hai hàm RPC, RLS chỉ cho `service_role`.
2. `src/querypilot/rag_retriever.py`:
   - `Embedder` và `OpenAIEmbedder` gọi `/embeddings`, `CachedEmbedder` LRU 512.
   - `RagStore` với `InMemoryRagStore` và `SupabaseRagStore`.
   - `SchemaRagRetriever` có hai chế độ `columns` và `tables`, số ví dụ tùy chọn.
   - `FullSchemaRetriever` có tùy chọn chỉ tên cột và tùy chọn ví dụ.
   - Danh sách chặn và đồ thị khóa ngoại theo `rag_design.md` mục 3 và 4.1.
3. `tests/test_rag_retriever.py`: RAG-C01 đến RAG-C06 và các ca mở rộng bảng trung gian, MMR.

## 3. Bộ đánh giá

1. `eval/datasets/golden_vi.yaml`: 16 đáp án hạt giống và câu bổ sung dạng `draft`, đáp án chạy thật trên BigQuery.
2. `eval/harness/`:
   - `scoring.py`: chuẩn hóa kết quả và so EX theo `evaluation_plan.md` mục 2.1, độ đo truy xuất, McNemar, bootstrap.
   - `guard.py`: bộ chặn chỉ đọc của thí nghiệm.
   - `run_ablation.py`: chạy cấu hình × lần chạy × câu hỏi, ghi JSONL vào `eval/results/`.
   - `report.py`: tổng hợp bảng số liệu.
3. `tests/test_eval_scoring.py`: test chuẩn hóa, EX, độ đo truy xuất, thống kê.

## 4. Chạy và báo cáo

1. Kiểm tra rò rỉ few-shot với câu đánh giá.
2. Chạy độ đo truy xuất trước, không tốn token LLM.
3. Chạy đủ cấu hình, mỗi cấu hình 3 lần.
4. `docs/reports/issue-21/rag-ablation.md`: số liệu, phân tích lỗi, ghi chú nghiên cứu và khuyến nghị.
5. `ruff check .`, `pytest -q`, cập nhật `WORKLOG.md`, commit trên nhánh, chưa push.

## Phụ thuộc

| Việc | Chặn bước |
| :--- | :--- |
| `LLM_API_KEY` trong `.env` do người chạy tự điền | Nhúng vector và sinh SQL |
| Thành chạy migration 003 trên Supabase | Kiểm chứng `SupabaseRagStore` thật, không chặn thí nghiệm |
| Hân đối chiếu công thức câu `draft` và few-shot | Khóa bộ câu hỏi |
