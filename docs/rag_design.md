# Thiết kế tầng truy xuất ngữ cảnh schema và ví dụ mẫu — QueryPilot

- **Mã đề tài:** `DATA-01`
- **Phiên bản:** `1.1`, cập nhật ngày `05-12-2026`, trạng thái đề nghị review
- **Phụ trách:** Vũ Thị Ngọc Mai, tài khoản `@meo225`
- **Thống nhất giao diện với:** Từ Hữu Minh Vũ, tài khoản `@thmvu`, phụ trách Context Adapter tại Issue #18
- **Issue liên quan:** [QueryPilot-BE #4](https://github.com/thanhpro82/QueryPilot-BE/issues/4)
- **Căn cứ:** [data_model.md](data_model.md) mục 3, 5 và 6, [safety_and_hitl.md](safety_and_hitl.md) mục 2, [api_spec.md](api_spec.md) phần quản trị schema, [adr/001-tech-stack-and-security.md](adr/001-tech-stack-and-security.md)

Tài liệu trả lời một câu hỏi: **trước khi sinh SQL, tác tử lấy thông tin bảng, cột và ví dụ mẫu từ đâu và lấy như thế nào**. Cách đo chất lượng truy xuất nằm tại [evaluation_plan.md](evaluation_plan.md) mục 2 và mục 4.

---

## 1. Vai trò của tầng truy xuất

Với mỗi câu hỏi tiếng Việt, tầng truy xuất trả về một gói ngữ cảnh gồm bảng, cột, đường nối bảng và ví dụ mẫu liên quan để bước sinh SQL dùng đúng tên, đúng giá trị và đúng công thức.

Lược đồ hiện chỉ có 7 bảng và 78 cột, đủ nhỏ để đưa toàn bộ vào prompt. Tầng truy xuất vẫn cần thiết vì ba lý do:
- **Ánh xạ giá trị:** Cột phân loại lưu bằng tiếng Anh. Từ "đồ nữ", "đã hủy", "áo khoác" phải khớp tới đúng `'Women'`, `'Cancelled'`, `'Outerwear & Coats'` qua danh sách giá trị mẫu của từng cột.
- **Chọn ví dụ mẫu:** Số cặp câu hỏi và SQL mẫu tăng dần theo phản hồi người dùng, không thể đưa hết vào prompt.
- **Giảm nhiễu:** Chỉ đưa cột liên quan giúp mô hình ít chọn nhầm cột có tên gần giống, ví dụ `users.traffic_source` và `events.traffic_source`.

Giả thuyết này được kiểm chứng bằng thí nghiệm so sánh C0 và C1 tại `evaluation_plan.md` mục 4. Nếu truy xuất cột không vượt cách đưa toàn bộ schema, nhóm giữ toàn bộ schema cho phần cột và chỉ truy xuất ví dụ mẫu cùng giá trị phân loại.

Định nghĩa chỉ số M01 đến M29 và quy ước QC-01 đến QC-10 của từ điển nghiệp vụ được đặt cố định trong system prompt, không truy xuất theo vector, vì đây là quy tắc luôn phải áp dụng.

---

## 2. Lưu trữ trên pgvector

Thiết kế dùng nguyên hai bảng đã chốt tại `data_model.md` mục 6.2 trên Supabase Postgres, không thêm bảng hoặc cột. Dự án chọn `pgvector` thay vì Qdrant để dùng chung cơ sở dữ liệu với hội thoại, checkpoint và nhật ký kiểm toán theo ADR 001.

### 2.1. Bảng schema_metadata

- **Đơn vị bản ghi:** Một dòng mức bảng với `column_name = NULL` cho mỗi bảng và một dòng cho mỗi cột, tổng cộng 7 dòng bảng và 78 dòng cột.
- **Điều kiện truy xuất:** Dòng cột có `is_allowed = true` và dòng bảng tương ứng cũng có `is_allowed = true`.
- **Giá trị mẫu:** `sample_values` chứa giá trị tiếng Anh đúng như trong dữ liệu kèm nhãn tiếng Việt theo từ điển nghiệp vụ mục 4. Danh sách được xác nhận bằng `SELECT DISTINCT` trên BigQuery trước khi nạp.

Văn bản được nhúng vector:

```text
Mức bảng:
Bảng {table_name} ({business_name_vi}). {description_vi}. Đơn vị bản ghi: {grain}. Cột phân vùng: {partition_column}.

Mức cột:
Bảng {table_name} ({business_name_vi của bảng}). Cột {column_name} kiểu {data_type}: {business_name_vi}. {description_vi}. Giá trị mẫu: {sample_values kèm nhãn tiếng Việt}.
```

Ví dụ:

```text
Bảng order_items (Chi tiết đơn hàng). Cột status kiểu STRING: Trạng thái dòng sản phẩm. Trạng thái của từng dòng sản phẩm trong đơn. Giá trị mẫu: Complete (hoàn tất, đã giao), Processing (đang xử lý), Shipped (đang giao), Cancelled (đã hủy), Returned (hoàn trả).
```

Văn bản giữ tên bảng và tên cột tiếng Anh để câu hỏi pha trộn như "GMV", "AOV" vẫn khớp.

### 2.2. Bảng few_shot_examples

- **Văn bản nhúng vector:** Chỉ `question_vi`, vì truy xuất so khớp câu hỏi mới với câu hỏi mẫu.
- **Điều kiện truy xuất:** `is_verified = true`.
- **Nội dung SQL:** Tuân thủ quy tắc biên soạn tại `evaluation_plan.md` mục 3.2, dùng tên bảng đầy đủ và không chứa cột bị chặn.
- **Bộ khởi tạo:** Khoảng 25 cặp với `source = 'curated'`, phủ các mẫu chỉ số trừ M12 đến M14, có ví dụ đếm tồn kho bằng `COUNTIF` và ví dụ lọc phân vùng theo tháng, quý, năm.
- **Tách biệt với bộ đánh giá:** Không trùng câu hỏi trong bộ đánh giá theo quy tắc rò rỉ tại `evaluation_plan.md` mục 3.2.
- **Bổ sung từ phản hồi ở P1:** Lượt có `feedback_rating = 1` được đề xuất với `source = 'user_feedback'` và `is_verified = false`, chỉ được truy xuất sau khi Admin xác nhận.

### 2.3. Mô hình embedding và chỉ mục

Vector có kích thước `1536` theo `data_model.md`. Từ ngày 11/12/2026, mô hình mặc định là `Alibaba:Qwen3.7-Text-Embedding` qua cổng FPT, hỗ trợ tiếng Việt và dùng chung key với mô hình ngôn ngữ. Mô hình này mặc định trả 1024 chiều, nên mọi lời gọi `/embeddings` gửi kèm `dimensions = 1536`. Trước đó hệ thống dùng `text-embedding-3-small` của OpenAI, đổi vì key OpenAI của dự án không còn hạn mức. Cấu hình qua biến môi trường phía server. Chỉ mục:

```sql
CREATE INDEX IF NOT EXISTS schema_metadata_embedding_hnsw
  ON schema_metadata USING hnsw (embedding vector_cosine_ops);
CREATE INDEX IF NOT EXISTS few_shot_examples_embedding_hnsw
  ON few_shot_examples USING hnsw (embedding vector_cosine_ops);
```

Khi Admin sửa metadata qua `PATCH /admin/schema`, Backend gọi `SchemaIndexer.areindex` để nhúng lại đúng dòng đó, đảm bảo lượt plan kế tiếp dùng metadata mới theo `api_spec.md`.

---

## 3. Danh sách chặn phía server

Ngoài cờ `is_allowed` do Admin quản lý, tầng truy xuất áp danh sách chặn cố định trong mã nguồn, không chỉnh được qua API, theo `safety_and_hitl.md` mục 2:

| Bảng | Cột bị chặn | Lý do |
| :--- | :--- | :--- |
| `users` | `first_name`, `last_name`, `email`, `street_address`, `postal_code`, `latitude`, `longitude` | Thông tin định danh cá nhân và địa chỉ |
| `events` | `ip_address` | Định danh thiết bị truy cập |
| `inventory_items` | `cost` | Giá vốn, chặn ở P0 theo Q-01 |
| `products` | `cost` | Giá vốn, chặn ở P0 theo Q-01 |

Đây là lớp phòng thủ bổ sung. Bộ kiểm tra SQL của Backend vẫn là lớp chặn bắt buộc phía sau.

---

## 4. Luồng truy xuất

```mermaid
flowchart TB
    Q["Câu hỏi độc lập tiếng Việt"] --> EMB["Nhúng vector câu hỏi"]
    EMB --> C1["Top 15 dòng cột<br/>schema_metadata"]
    EMB --> C2["Top 10 ứng viên<br/>few_shot_examples"]
    C1 --> G["Gom theo bảng, loại bảng dưới ngưỡng"]
    G --> X["Mở rộng: dòng bảng, cột khóa,<br/>created_ym và bảng trung gian"]
    X --> D["Áp danh sách chặn"]
    C2 --> F["Lọc ngưỡng tương đồng, chọn 3 ví dụ bằng MMR"]
    D --> OUT["RetrievalContext"]
    F --> OUT
```

1. **Đầu vào là câu hỏi độc lập.** Với câu nối tiếp như "Còn tháng 8 thì sao?", Planner viết lại thành câu đầy đủ trước khi gọi tầng truy xuất.
2. **Truy xuất cột:**

```sql
SELECT c.id, c.table_name, c.column_name, c.data_type, c.business_name_vi,
       c.description_vi, c.sample_values, 1 - (c.embedding <=> $1) AS score
FROM schema_metadata AS c
JOIN schema_metadata AS t
  ON t.table_name = c.table_name AND t.column_name IS NULL
WHERE c.column_name IS NOT NULL
  AND c.is_allowed = true
  AND t.is_allowed = true
ORDER BY c.embedding <=> $1
LIMIT 15;
```

3. **Gom theo bảng.** Điểm bảng bằng điểm cao nhất trong các cột của bảng. Bảng dưới `min_table_score` bị loại.
4. **Mở rộng.** Mỗi bảng được chọn có thêm dòng mức bảng, khóa chính, khóa ngoại và `created_ym` nếu bảng có phân vùng. Hai bảng không nối trực tiếp được bổ sung bảng trung gian theo đồ thị khóa ngoại ở mục 4.1.
5. **Áp danh sách chặn** tại mục 3 lần cuối.
6. **Chọn ví dụ mẫu.** Lấy 10 ứng viên có `is_verified = true`, loại ứng viên dưới `min_example_score`, chọn 3 ví dụ bằng Maximal Marginal Relevance với hệ số `0,7` để tránh trùng lặp.
7. **Cờ độ tin cậy thấp.** Đặt `low_confidence = true` khi không bảng nào vượt `min_table_score`, để Ambiguity Detector cân nhắc hỏi lại.

Giá trị khởi đầu `min_table_score = 0,30` và `min_example_score = 0,50` được hiệu chỉnh bằng độ phủ truy xuất trong lần chạy baseline.

### 4.1. Đồ thị khóa ngoại

Lấy từ sơ đồ quan hệ tại `data_model.md` mục 3.1:

| Cạnh nối | Bội số | Ghi chú gửi kèm cho mô hình |
| :--- | :--- | :--- |
| `order_items.order_id = orders.order_id` | Nhiều đến một | Đếm đơn bằng `COUNT(DISTINCT order_id)`, không dùng `SUM(orders.num_of_item)` sau khi nối |
| `order_items.product_id = products.id` | Nhiều đến một | |
| `order_items.user_id = users.id` | Nhiều đến một | |
| `order_items.inventory_item_id = inventory_items.id` | Một đến một | |
| `orders.user_id = users.id` | Nhiều đến một | |
| `inventory_items.product_id = products.id` | Nhiều đến một | |
| `inventory_items.product_distribution_center_id = distribution_centers.id` | Nhiều đến một | Dùng cho tồn kho theo kho |
| `products.distribution_center_id = distribution_centers.id` | Nhiều đến một | Dùng cho đơn bán theo kho phụ trách |
| `events.user_id = users.id` | Nhiều đến một | `user_id` có thể rỗng, đếm phiên bằng `session_id` |

---

## 5. Hợp đồng giao diện với Context Adapter

Vũ cắm tầng truy xuất vào LangGraph theo các kiểu dữ liệu dưới đây. Mai triển khai lớp thực thi gọi thẳng pgvector, không qua LlamaIndex, xem mục 5.1. Mọi thay đổi tên trường phải cập nhật tài liệu này trước khi sửa mã.

```python
from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, Protocol

Role = Literal["analyst", "admin"]
Difficulty = Literal["easy", "medium", "hard"]


@dataclass(frozen=True, slots=True)
class RetrievalRequest:
    question: str  # Câu hỏi độc lập do Planner viết lại
    role: Role  # Lấy từ JWT đã xác minh
    conversation_id: str | None = None  # Chỉ dùng để ghi log
    top_k_columns: int = 15
    top_k_examples: int = 3


@dataclass(frozen=True, slots=True)
class ColumnContext:
    column_name: str
    data_type: str
    business_name_vi: str
    description_vi: str
    sample_values: tuple[str, ...]
    score: float | None  # None khi cột được thêm ở bước mở rộng


@dataclass(frozen=True, slots=True)
class TableContext:
    table_name: str
    fq_name: str  # querypilot-data01.thelook_ecommerce_dw.<tên_bảng>
    business_name_vi: str
    description_vi: str
    partition_column: str | None
    columns: tuple[ColumnContext, ...]
    score: float


@dataclass(frozen=True, slots=True)
class JoinHint:
    left: str
    right: str
    cardinality: Literal["many_to_one", "one_to_one"]
    note_vi: str | None = None


@dataclass(frozen=True, slots=True)
class FewShotExample:
    id: str
    question_vi: str
    sql_query: str
    tables_used: tuple[str, ...]
    difficulty: Difficulty
    score: float


@dataclass(frozen=True, slots=True)
class RetrievalContext:
    tables: tuple[TableContext, ...]
    join_hints: tuple[JoinHint, ...]
    examples: tuple[FewShotExample, ...]
    low_confidence: bool
    retriever_version: str
    latency_ms: int

    def to_prompt_block(self) -> str:
        """Dựng khối ngữ cảnh ổn định để chèn vào prompt của SQL Generator."""
        raise NotImplementedError


class RetrievalUnavailableError(RuntimeError):
    """Không kết nối được kho vector hoặc dịch vụ embedding."""


class ContextRetriever(Protocol):
    async def aretrieve(self, request: RetrievalRequest) -> RetrievalContext: ...


class SchemaIndexer(Protocol):
    async def areindex(self, schema_id: str) -> None: ...
```

| Mã | Cam kết |
| :--- | :--- |
| RAG-C01 | Kết quả không bao giờ chứa cột trong danh sách chặn hoặc cột có `is_allowed = false` |
| RAG-C02 | `fq_name` luôn ở dạng đầy đủ khớp bộ kiểm tra nguồn của Backend |
| RAG-C03 | Ngữ cảnh rỗng trả `RetrievalContext` với `low_confidence = true`, không ném lỗi |
| RAG-C04 | Lỗi hạ tầng ném `RetrievalUnavailableError`. Context Adapter chuyển lượt sang `failed` với mã `INTERNAL_ERROR`, không sinh SQL khi thiếu ngữ cảnh |
| RAG-C05 | `to_prompt_block()` cho cùng đầu vào luôn trả cùng chuỗi, giúp kết quả đánh giá tái lập được |
| RAG-C06 | Thời gian phản hồi phân vị 95 dưới `500 ms`, vector của câu hỏi được lưu đệm |

### 5.1. Gọi thẳng pgvector, không dùng LlamaIndex

Nhóm chốt ngày 09/12/2026 không dùng LlamaIndex. Lớp thực thi tại `src/querypilot/rag_retriever.py` gọi hai hàm SQL `match_schema_columns` và `match_few_shot_examples` của migration 003 qua PostgREST bằng `httpx`, cùng cách truy cập Supabase với `preview_store.py`. Embedding gọi endpoint `/embeddings` tương thích OpenAI, mô hình đổi qua `EMBEDDING_MODEL`. Chọn ví dụ bằng MMR viết trong cùng module.

Lý do:

- Logic truy xuất cần lọc `is_allowed` theo cả dòng bảng và dòng cột, mở rộng khóa ngoại, chặn cột ở bước cuối. Các phần này đều phải tự viết dù có LlamaIndex, nên thư viện không giảm được mã nhưng thêm một lớp phụ thuộc.
- `PGVectorStore` của LlamaIndex tự tạo bảng riêng với cấu trúc cố định. Dùng nó sẽ phải lưu hai bản metadata, lệch nguồn sự thật tại `data_model.md` và trang quản trị schema.
- Ít thành phần hơn thì ít chỗ hỏng hơn, đúng nguyên tắc tối giản trong báo cáo thí nghiệm issue 21.

Giao diện `ContextRetriever` và `SchemaIndexer` tại `src/querypilot/retrieval.py` giữ nguyên.

---

## 6. Câu hỏi mở

| Mã | Nội dung | Người chốt |
| :--- | :--- | :--- |
| R-01 | Nhà cung cấp embedding được chốt cùng quyết định mô hình ngôn ngữ trong ADR 001. Mô hình thay thế phải hỗ trợ tiếng Việt và có đầu ra 1536 chiều, nếu không cần migration cột `embedding`. Đã chốt ngày 11/12/2026: `Alibaba:Qwen3.7-Text-Embedding` với `dimensions = 1536` qua cổng FPT, đổi mô hình phải nhúng lại toàn bộ dữ liệu và đo lại ngưỡng điểm, theo #48 | Mai |
| R-02 | Cách nhận biết dòng cần nhúng lại khi bước nhúng sau `PATCH /admin/schema` thất bại. Đề xuất so `updated_at` với thời điểm nhúng gần nhất | Mai, Vũ |
| R-03 | Nếu baseline cho thấy truy xuất bỏ sót tên riêng như tên kho, thương hiệu, bổ sung tìm kiếm theo từ khóa kết hợp với tìm kiếm vector | Mai |
