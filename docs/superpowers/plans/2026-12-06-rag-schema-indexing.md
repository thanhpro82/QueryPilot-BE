# Kế hoạch thực hiện #21

Thiết kế tại `docs/superpowers/specs/2026-12-06-rag-schema-indexing-design.md`. Hạn hoàn thành 11/12/2026. Nhánh `feat/rag-schema-indexing` tách từ develop sau khi #20 vào.

Thứ tự chia hai đợt. Đợt A không cần PR #22 nên làm ngay. Đợt B cần `src/querypilot/retrieval.py` của #22 có trên develop.

## Đợt A · Làm ngay

### A1. Đồng bộ tài liệu

1. `data_model.md` mục 5.3: đổi công thức tồn kho sang `COUNTIF(sold_at IS NULL)` theo cặp `product_id`, `product_distribution_center_id`, giữ cả cặp đã về 0, khớp M15 và M16 của `business_glossary.md`.
2. `data_model.md` mục 6.2 bảng `system_settings`: thêm `low_stock_threshold` mặc định `3` theo O-03, đổi `max_sql_retries` từ `3` sang `2` theo quyết định Q-05. Sửa `retry_count` mục 5 thành giới hạn bởi `max_sql_retries`.
3. `data_model.md` mục 6.2 bảng 6 và 7: ghi ràng buộc duy nhất `(table_name, column_name)`, quy ước id UUID v5, hai hàm RPC và tham chiếu tới migration 003.
4. `docs/README.md`: `evaluation_plan.md` và `rag_design.md` chuyển sang hoàn thành, bộ tài liệu BA đã merge tại PR #17.
5. Ghi lại các chỗ lệch không thuộc tài liệu của Mai để báo trong PR: `api_spec.md` ngưỡng 10, ADR 001 và `architecture_diagram.md` một lần sửa lỗi, `user_stories.md` Q-05 còn mở, đáp án M03 dùng ngưỡng 10.

### A2. Migration `migrations/003_rag_vector_store.sql`

Đánh số 003 vì #22 đã dùng 002.

1. `create extension if not exists vector with schema extensions`.
2. Bảng `schema_metadata` đúng cột tại `data_model.md` mục 6.2: `embedding extensions.vector(1536)` cho phép NULL, `is_allowed boolean not null default true`, `sample_values jsonb not null default '[]'`, `unique nulls not distinct (table_name, column_name)`, `check (data_type is not null or column_name is null)`.
3. Bảng `few_shot_examples`: `check difficulty in ('easy','medium','hard')`, `check source in ('curated','user_feedback','admin')`, `is_verified boolean not null default false`, `tables_used text[] not null`.
4. `updated_by` và `created_by` để `uuid` không khóa ngoại vì `user_profiles` chưa có migration. Ghi chú thêm khóa ngoại khi bảng đó được tạo.
5. Hai chỉ mục HNSW đúng tên tại `rag_design.md` mục 2.3.
6. Hàm `match_schema_columns(query_embedding vector(1536), match_count int)` chạy câu SQL tại `rag_design.md` mục 4 bước 2, thêm `c.embedding is not null`. Hàm `match_few_shot_examples(query_embedding vector(1536), match_count int)` lọc `is_verified = true`, trả cả `embedding` để tính MMR. Cả hai `language sql stable security invoker set search_path = public, extensions`.
7. Bật RLS, `revoke all` từ `anon` và `authenticated`, cấp `select, insert, update` cho `service_role`, `revoke execute` hai hàm khỏi `public` và cấp cho `service_role`. Theo mẫu của migration 001 và 002.
8. Kiểm chứng: chạy trên Supabase. Gọi thử RPC với vector 0 bằng service role thì thành công, bằng anon key thì bị từ chối.

### A3. Dữ liệu nạp schema `seeds/schema_metadata.json`

1. Lấy 7 bảng và 78 cột, kiểu dữ liệu, tên nghiệp vụ và mô tả từ `data_model.md` mục 3.3. Mô tả dòng bảng chứa câu "Đơn vị bản ghi" và ghi chú vận hành mục 3.2.
2. Giá trị mẫu kèm nhãn tiếng Việt lấy từ `business_glossary.md` mục 4. Chỉ cột phân loại có ít giá trị mới có danh sách: `status` của hai bảng đơn, `gender`, `category`, `department`, `product_department`, `product_category`, `country`, hai cột `traffic_source`, `browser`, `event_type`, `distribution_centers.name`. Cột tự do như `brand`, `name`, `city` chỉ ghi vài ví dụ.
3. Viết `seeds/sample_values_check.sql` gồm `SELECT DISTINCT` cho các cột trên. Dry-run trước để xem dung lượng, chạy trong BigQuery console, đối chiếu và ghi ngày đo vào trường `verified_at` của file nạp.
4. Mười cột thuộc danh sách chặn có `is_allowed = false`.

### A4. Dữ liệu nạp few-shot `seeds/few_shot_examples.json`

Khoảng 25 cặp, tham khảo `business_glossary.md` mục 7, không lấy lại 17 câu hạt giống của `evaluation_plan.md` mục 3.3. Phủ các chỉ số trừ M12 đến M14:

| Nhóm | Chỉ số và mẫu câu dự kiến |
| :--- | :--- |
| Bán hàng | M01 doanh thu tháng 3/2025, M02 GMV quý 1/2025 theo ngành hàng, M03 doanh thu hoàn tất theo tháng năm 2024, M05 đơn hợp lệ năm 2024, M06 số sản phẩm bán theo danh mục tháng 5/2025, M07 AOV theo tháng năm 2024, M08 giá bán trung bình theo ngành hàng quý 2/2025, M09 tỷ lệ hủy theo tháng năm 2024, M10 tỷ lệ hoàn trả theo danh mục quý 2/2025, M11 top 5 thương hiệu theo số lượng quý 2/2025 bằng `RANK()`, M04 số đơn theo quốc gia khách tháng 6/2025 |
| Tồn kho | M15 tồn kho theo kho, M16 sản phẩm Dresses sắp hết hàng ở kho Houston với `COUNTIF` và `HAVING < 3`, M17 giá trị tồn theo ngành hàng, M18 tuổi tồn kho theo danh mục, M19 số ngày bán được hàng theo kho |
| Vận hành | M20 thời gian giao theo quốc gia năm 2024, M21 thời gian xử lý đơn tháng 9/2025, M22 đơn chờ giao theo trạng thái |
| Khách hàng | M23 khách mới theo nguồn truy cập năm 2024, M24 khách mua theo tháng quý 3/2025, M25 doanh thu mỗi khách theo giới tính năm 2025 |
| Web | M26 số phiên theo trình duyệt tháng 8/2025, M27 chuyển đổi theo nguồn quý 2/2025, M29 tỷ lệ bỏ giỏ tháng 7/2025 |
| Khó | So sánh doanh thu theo ngành hàng giữa 2024 và 2025 bằng `WITH`, top 3 kho theo doanh thu mỗi quý 2025 qua `products.distribution_center_id` |

Mỗi cặp phải:
1. Theo quy tắc `evaluation_plan.md` mục 3.2: công thức đúng mã chỉ số, tên bảng đầy đủ, lọc cả `created_ym` và `created_at` khi có kỳ, kỳ tuyệt đối, không dùng cột bị chặn.
2. Qua dry-run dưới 52.428.800 byte, chạy thật một lần. Ghi `dry_run_bytes` và `verified_at` vào file nạp, không ghi vào bảng.
3. Có cosine dưới 0,95 với mọi câu hỏi đánh giá, kiểm tra ở bước B5.
4. Được Hân đối chiếu công thức như đáp án chuẩn trước khi đặt `is_verified = true`.

Ví dụ M16 dùng ngưỡng 3 là giá trị mặc định. Ghi chú cho Vũ: khi Admin đổi ngưỡng, prompt của SQL Generator cần nhận ngưỡng hiện hành từ `system_settings`.

### A5. Test dữ liệu nạp `tests/test_rag_seed_data.py`

Không cần mạng:
1. Đúng 7 dòng bảng và 78 dòng cột. Tập `(table, column, data_type)` khớp danh sách lấy từ `data_model.md` mục 3.3.
2. Mọi cột trong danh sách chặn có `is_allowed = false`.
3. Mọi SQL few-shot parse được bằng sqlglot dialect bigquery, đúng một câu `SELECT` hoặc `WITH`, mọi bảng có dạng `querypilot-data01.thelook_ecommerce_dw.<bảng>`.
4. Không cột nào thuộc danh sách chặn, kể cả qua alias, dùng `sqlglot.optimizer.qualify` với schema từ file nạp.
5. Có lọc `created_ym` khi lọc thời gian trên bảng phân vùng.
6. `tables_used` khớp các bảng thực tế trong SQL. `difficulty` và `source` hợp lệ.
7. Không câu hỏi few-shot nào trùng nguyên văn với câu hỏi hạt giống của `evaluation_plan.md` mục 3.3.

## Đợt B · Sau khi #22 vào develop

Trước khi bắt đầu: merge develop vào nhánh, chạy toàn bộ test hiện có.

### B1. Cấu hình và phụ thuộc

1. `pyproject.toml`: thêm `llama-index-core>=0.14,<0.15` và `llama-index-embeddings-openai>=0.8,<0.9`. Kiểm tra cài được trên Python 3.11 như CI.
2. `config.py`: `embedding_base_url` mặc định `https://api.openai.com/v1`, `embedding_model` mặc định `text-embedding-3-small`, `embedding_api_key: SecretStr`, `rag_min_table_score = 0.30`, `rag_min_example_score = 0.50`. Thêm tên biến vào `.env.example`, không ghi giá trị bí mật.
3. Nếu endpoint không phải OpenAI bị `OpenAIEmbedding` từ chối tên mô hình, đổi sang `OpenAILikeEmbedding`. Mọi chỗ dùng embedding đi qua một protocol `Embedder` để test dùng bản giả.

### B2. Lớp lưu trữ `src/querypilot/rag_store.py`

1. `RagStore` gọi PostgREST bằng `httpx.AsyncClient`, timeout 5 giây, header service role như `preview_store.py`.
2. Hàm `match_columns`, `match_examples`, `table_rows(names)` lấy dòng bảng và cột của các bảng được chọn, có lọc `is_allowed`, `get_row(id)`, `rows_of_table(name)`, `update_embedding(id, vector)`, `upsert_schema(rows, overwrite)`, `upsert_examples(rows, overwrite)`.
3. Vector gửi dạng chuỗi `[x1,...,x1536]`. Kiểm tra đủ 1536 chiều trước khi ghi.
4. Thiếu cấu hình, lỗi `httpx` hoặc JSON sai cấu trúc đều chuyển thành `RetrievalUnavailableError`.
5. Test bằng `httpx.MockTransport`: đúng URL, header, tham số lọc, chuyển lỗi đúng loại.

### B3. Bộ truy xuất `src/querypilot/rag_retriever.py`

1. Hằng số `BLOCKED_COLUMNS` theo `rag_design.md` mục 3 và `FK_EDGES` theo mục 4.1 kèm bội số và ghi chú.
2. `CachedEmbedder` bọc `OpenAIEmbedding`, LRU 512 mục theo `(model, question)`.
3. `SchemaColumnRetriever` và `FewShotRetriever` kế thừa `BaseRetriever`. Nhận `QueryBundle` đã có embedding nên câu hỏi chỉ nhúng một lần.
4. `PgVectorContextRetriever.aretrieve(request)` theo `rag_design.md` mục 4:
   1. Nhúng câu hỏi.
   2. Chạy song song truy xuất cột với `top_k_columns` và lấy 10 ứng viên ví dụ. Bỏ bước ví dụ khi `top_k_examples = 0`, dùng cho cấu hình C1.
   3. Gom theo bảng, điểm bảng là điểm cột cao nhất, loại bảng dưới `rag_min_table_score`.
   4. Không còn bảng nào thì trả ngữ cảnh rỗng với `low_confidence = true`.
   5. Mở rộng dòng bảng, khóa chính, khóa ngoại và `created_ym`. Thêm bảng trung gian bằng BFS. Bỏ bảng có dòng bảng `is_allowed = false`.
   6. Lọc lần cuối bằng `BLOCKED_COLUMNS`.
   7. Tạo `JoinHint` cho mọi cạnh có cả hai đầu trong tập bảng cuối.
   8. Chọn ví dụ trên `rag_min_example_score` bằng MMR 0,7.
   9. Sắp xếp và làm tròn điểm theo quyết định 6 của spec. `fq_name` lấy từ `bigquery_project` và `bigquery_dataset`. `retriever_version` là `pgvector-v1:<embedding_model>`. Đo `latency_ms`.
5. `FullSchemaRetriever` cho cấu hình C0: đọc mọi dòng được phép, không nhúng vector, không ví dụ, điểm 0. Dùng để thay `StaticSchemaRetriever` khi đo baseline, khớp định nghĩa C0 trong `evaluation_plan.md` mục 4.
6. `PgVectorSchemaIndexer.areindex(schema_id)` theo quyết định 8 của spec. Văn bản nhúng theo mẫu `rag_design.md` mục 2.1, viết trong hàm `embedding_text(row, table_row)` dùng chung với lệnh nạp.

### B4. Test hợp đồng `tests/test_rag_retriever.py`

Dùng `RagStore` và `Embedder` giả, không gọi mạng:

| Mã | Ca kiểm thử |
| :--- | :--- |
| RAG-C01 | Kho giả trả cột bị chặn với điểm cao nhất, cột `is_allowed = false`, dòng bảng bị ẩn, cột chặn xuất hiện ở bước mở rộng. Mọi trường hợp đều không có trong kết quả và trong `to_prompt_block()` |
| RAG-C02 | Mọi `fq_name` khớp `^querypilot-data01\.thelook_ecommerce_dw\.[a-z_]+$` và khớp bộ kiểm tra nguồn của `sql_policy.py` |
| RAG-C03 | Không có kết quả, hoặc mọi điểm dưới ngưỡng, thì trả `low_confidence = true` và không ném lỗi |
| RAG-C04 | Lỗi embedding, timeout, HTTP 500, JSON sai đều ném `RetrievalUnavailableError`. Một test qua `process_plan` của #22 cho thấy lượt kết thúc `failed` với `INTERNAL_ERROR` |
| RAG-C05 | Gọi hai lần và gọi với thứ tự dòng trả về bị xáo trộn đều cho cùng chuỗi `to_prompt_block()` |
| RAG-C06 | Cùng câu hỏi gọi hai lần thì embedder chỉ được gọi một lần |

Thêm các ca: bảng trung gian `orders` với `products` kéo `order_items`, `distribution_centers` với `order_items` chọn đường theo thứ tự cạnh, `top_k_examples = 0` không gọi kho ví dụ, MMR không chọn hai ví dụ gần trùng, `areindex` dòng bảng nhúng lại các cột, id lạ ném `LookupError`.

### B5. Lệnh nạp `src/querypilot/rag_seed.py`

1. `python -m querypilot.rag_seed --schema --examples` kiểm tra file nạp bằng cùng hàm của test A5, nhúng theo lô và upsert. Mặc định bỏ qua dòng đã có để không ghi đè chỉnh sửa của Admin. `--overwrite` để ghi đè, `--reembed` nhúng lại toàn bộ cho R-02, `--dry-run` chỉ in kế hoạch.
2. `--check-leakage` nhúng câu hỏi đánh giá và báo mọi cặp có cosine từ 0,95. Nguồn câu hỏi là `eval/datasets/golden_vi.yaml` khi đã có, nếu chưa có thì đọc bảng câu hỏi tại `evaluation_plan.md` mục 3.3.
3. In số dòng đã thêm, bỏ qua, nhúng lại. Mã thoát khác 0 khi kiểm tra thất bại.

### B6. Kiểm chứng trên môi trường thật

1. Chạy migration 003 trên Supabase. Chạy `rag_seed --dry-run`, sau đó chạy thật. Đối chiếu đủ 85 dòng schema và số ví dụ.
2. `rag_seed --check-leakage` không còn cặp nào từ 0,95.
3. `scripts/rag_bench.py` chạy 17 câu hạt giống, mỗi câu 3 lần. Ghi phân vị 95 của lượt đầu và của lượt có cache. Kỳ vọng dưới 500 ms theo RAG-C06.
4. Kiểm tra tay 5 câu M01, M03, M04, H01, H03: bảng mong đợi có mặt, không có cột bị chặn, bảng trung gian hợp lý. Ghi kết quả vào PR.
5. Thử nối `PgVectorContextRetriever` vào `dependencies()` của `query_plan.py` ở máy local. Ghi lại những câu bị bộ kiểm tra SQL chặn do allowlist hẹp để gửi Vũ.

### B7. Hoàn tất

1. `rag_design.md` lên 1.2: ghi các quyết định cài đặt và đề xuất cho R-02. Không đổi hợp đồng mục 5.
2. Chạy `ruff check .` và `pytest -q`.
3. Cập nhật `WORKLOG.md`.
4. Mở PR vào develop, tiêu đề `feat(rag): nạp schema và few-shot vào pgvector, cài đặt ContextRetriever và SchemaIndexer (#21)`, kèm `Closes #21`. Mục bàn giao cho Vũ gồm:
   - cách khởi tạo retriever,
   - nơi gọi `areindex`,
   - cờ chọn C0, C1, C2,
   - danh sách tài liệu còn lệch.
5. Việc nối retriever vào `dependencies()` do Vũ quyết định sau khi mở rộng allowlist. PR này không đổi mặc định của luồng plan.

## Phụ thuộc cần xin trước

| Việc | Người | Chặn bước |
| :--- | :--- | :--- |
| Merge PR #22 | Vũ | Toàn bộ đợt B |
| Service role key Supabase và quyền chạy migration | Thành hoặc Vũ | A2 bước 8, B6 |
| API key embedding cho `text-embedding-3-small` theo R-01 | Thành | B6 |
| Hân đối chiếu công thức few-shot | Hân | Đặt `is_verified = true` |
| Mở rộng allowlist bộ kiểm tra SQL | Vũ | Nối retriever vào luồng plan, không chặn merge #21 |
