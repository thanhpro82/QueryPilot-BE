# Thiết kế tầng truy xuất ngữ cảnh schema và ví dụ mẫu — QueryPilot

- **Mã đề tài:** `DATA-01`
- **Phiên bản:** `1.0`, cập nhật ngày `05-12-2026`, trạng thái đề nghị review
- **Phụ trách:** Vũ Thị Ngọc Mai, tài khoản `@meo225`
- **Người thống nhất giao diện:** Từ Hữu Minh Vũ, tài khoản `@thmvu`, phụ trách bộ chuyển đổi ngữ cảnh trong luồng LangGraph tại Issue #18
- **Issue liên quan:** [QueryPilot-BE #4](https://github.com/thanhpro82/QueryPilot-BE/issues/4)
- **Căn cứ:** [data_model.md](data_model.md) mục 3, mục 5 và mục 6, [safety_and_hitl.md](safety_and_hitl.md) mục 2, [api_spec.md](api_spec.md) phần quản trị schema, [adr/001-tech-stack-and-security.md](adr/001-tech-stack-and-security.md), `business_glossary.md` (PR #17, chờ hợp nhất)
- **Tài liệu cùng bộ:** [evaluation_plan.md](evaluation_plan.md)

---

## 1. Mục tiêu

Với mỗi câu hỏi tiếng Việt, tầng truy xuất trả về một gói ngữ cảnh gọn để bước sinh SQL dùng đúng bảng, đúng cột, đúng giá trị tiếng Anh trong dữ liệu và học theo các cặp câu hỏi, câu SQL đã kiểm chứng. Tầng này phải đáp ứng bốn yêu cầu:

1. **Đúng quyền:** Không bao giờ đưa cột bị chặn vào ngữ cảnh gửi cho mô hình ngôn ngữ.
2. **Đủ để sinh SQL đúng:** Gồm bảng liên quan, cột khóa nối bảng, cột phân vùng `created_ym` và danh sách giá trị mẫu để ánh xạ từ tiếng Việt.
3. **Cập nhật ngay:** Khi Admin sửa mô tả qua `PATCH /admin/schema`, lượt plan kế tiếp dùng metadata mới theo `api_spec.md`.
4. **Đo được:** Chất lượng truy xuất được báo cáo bằng chỉ số tại mục 7 trong cùng lần chạy đánh giá.

---

## 2. Vị trí trong kiến trúc

```mermaid
flowchart LR
    P["Planner và Ambiguity Detector<br/>viết lại câu hỏi độc lập"] --> CA["Context Adapter<br/>Issue #18, Vũ"]
    CA -->|"RetrievalRequest"| R["ContextRetriever<br/>Issue #4, Mai"]
    R --> E["Mô hình embedding"]
    R --> PG[("Supabase Postgres + pgvector<br/>schema_metadata, few_shot_examples")]
    R -->|"RetrievalContext"| CA
    CA --> G["SQL Generator"]
    G --> V["Validator và Dry-Run Gate"]
```

Tầng truy xuất chỉ đọc kho vector trên Supabase Postgres, không gọi BigQuery và không tự sinh SQL. Bộ kiểm tra SQL của Backend vẫn là lớp chặn quyền bắt buộc phía sau, tầng truy xuất chỉ giảm khả năng mô hình nhìn thấy cột bị chặn.

---

## 3. Cấu trúc lưu trữ trên pgvector

Thiết kế dùng nguyên hai bảng đã chốt tại `data_model.md` mục 6.2, không thêm bảng hoặc cột mới. Dự án chọn `pgvector` trên Supabase thay vì Qdrant để dùng chung cơ sở dữ liệu với hội thoại, checkpoint và nhật ký kiểm toán như quyết định tại ADR 001.

### 3.1. Bảng schema_metadata

| Thành phần | Quy ước |
| :--- | :--- |
| Đơn vị bản ghi | Một dòng cho mỗi bảng với `column_name = NULL` và một dòng cho mỗi cột. Tổng cộng 7 dòng mức bảng và 78 dòng mức cột theo `data_model.md` mục 3.3 |
| Điều kiện được truy xuất | Dòng cột có `is_allowed = true` và dòng mức bảng tương ứng cũng có `is_allowed = true`. Tắt bảng làm mất quyền dùng mọi cột của bảng theo `api_spec.md` |
| Giá trị mẫu | `sample_values` chứa danh sách giá trị phân loại bằng tiếng Anh như trong dữ liệu, ví dụ `["Complete", "Processing", "Shipped", "Cancelled", "Returned"]`, kèm nhãn tiếng Việt lấy từ mục 4 của từ điển nghiệp vụ |
| Vector | `embedding vector(1536)`, chỉ mục `HNSW` với độ đo cosine |

Văn bản được nhúng vector cho từng loại dòng:

```text
Mức bảng:
Bảng {table_name} ({business_name_vi}). {description_vi}. Đơn vị bản ghi: {grain}. Cột phân vùng: {partition_column}.

Mức cột:
Bảng {table_name} ({business_name_vi của bảng}). Cột {column_name} kiểu {data_type}: {business_name_vi}. {description_vi}. Giá trị mẫu: {sample_values kèm nhãn tiếng Việt}.
```

Ví dụ một dòng mức cột sau khi ghép:

```text
Bảng order_items (Chi tiết đơn hàng). Cột status kiểu STRING: Trạng thái dòng sản phẩm. Trạng thái của từng dòng sản phẩm trong đơn. Giá trị mẫu: Complete (hoàn tất, đã giao), Processing (đang xử lý), Shipped (đang giao), Cancelled (đã hủy), Returned (hoàn trả).
```

Văn bản giữ nguyên tên bảng và tên cột tiếng Anh để câu hỏi pha trộn như "GMV", "AOV", "status" vẫn khớp.

### 3.2. Bảng few_shot_examples

| Thành phần | Quy ước |
| :--- | :--- |
| Văn bản nhúng vector | Chỉ `question_vi`, vì truy xuất so khớp câu hỏi mới với câu hỏi mẫu |
| Điều kiện được truy xuất | `is_verified = true` |
| Nội dung câu SQL | Dùng tên bảng đầy đủ `` `querypilot-data01.thelook_ecommerce_dw.<tên_bảng>` ``, tuân thủ quy tắc biên soạn đáp án tại `evaluation_plan.md` mục 4.4 và không chứa cột bị chặn |
| Bộ khởi tạo | Khoảng 25 cặp do QA biên soạn với `source = 'curated'`, bao phủ các mẫu chỉ số M01 đến M29 trừ M12 đến M14, có ví dụ đếm tồn kho bằng `COUNTIF` của M16 và ví dụ lọc phân vùng theo tháng, quý, năm |
| Tách biệt với bộ đánh giá | Không trùng câu hỏi trong `eval/datasets/golden_vi.yaml`. Quy tắc kiểm tra rò rỉ tại `evaluation_plan.md` mục 4.4 |

### 3.3. Mô hình embedding và chỉ mục

- Kích thước vector cố định `1536` theo `data_model.md`. Mô hình mặc định đề xuất là `text-embedding-3-small`, hỗ trợ đa ngôn ngữ gồm tiếng Việt, cấu hình qua biến môi trường phía server. Đổi sang mô hình khác kích thước đòi hỏi migration cột `embedding` và nhúng lại toàn bộ.
- Chỉ mục đề xuất cho Supabase:

```sql
CREATE INDEX IF NOT EXISTS schema_metadata_embedding_hnsw
  ON schema_metadata USING hnsw (embedding vector_cosine_ops);
CREATE INDEX IF NOT EXISTS few_shot_examples_embedding_hnsw
  ON few_shot_examples USING hnsw (embedding vector_cosine_ops);
```

- Văn bản nhúng vector và số hiệu mô hình được ghi vào `retriever_version` của kết quả truy xuất để báo cáo đánh giá truy vết được.

### 3.4. Nạp dữ liệu và cập nhật

1. **Khởi tạo:** Kịch bản nạp trong Sprint 2 đọc mô tả bảng, cột tại `data_model.md` mục 3.3 và ánh xạ giá trị tại từ điển nghiệp vụ mục 4, ghi vào `schema_metadata` rồi nhúng vector. Danh sách giá trị phân loại như 26 danh mục và danh sách quốc gia được xác nhận bằng truy vấn `SELECT DISTINCT` trên BigQuery trước khi nạp.
2. **Admin sửa metadata:** Sau khi `PATCH /admin/schema` lưu thành công, Backend gọi `SchemaIndexer.areindex(id)` tại mục 6.2 để nhúng lại đúng dòng đó trong cùng yêu cầu. Nếu nhúng lại thất bại, nội dung sửa vẫn được lưu, Backend ghi log lỗi và dòng được nhúng lại ở lần đồng bộ kế tiếp theo cách nhận biết tại câu hỏi mở R-02. Trong lúc chờ, tầng truy xuất dùng vector cũ để tìm kiếm nhưng luôn đọc `description_vi` mới nhất khi dựng ngữ cảnh.
3. **Ví dụ mẫu từ phản hồi ở P1:** Lượt `completed` có `feedback_rating = 1` được đề xuất thành ví dụ với `source = 'user_feedback'` và `is_verified = false`. Chỉ khi Admin xác nhận `is_verified = true` thì ví dụ mới được truy xuất.

---

## 4. Danh sách chặn phía server

Ngoài cờ `is_allowed` do Admin quản lý, tầng truy xuất áp danh sách chặn cố định trong mã nguồn, không chỉnh được qua API, theo `safety_and_hitl.md` mục 2 và quy ước QC-09:

| Bảng | Cột bị chặn | Lý do |
| :--- | :--- | :--- |
| `users` | `first_name`, `last_name`, `email`, `street_address`, `postal_code`, `latitude`, `longitude` | Thông tin định danh cá nhân và địa chỉ |
| `events` | `ip_address` | Định danh thiết bị truy cập |
| `inventory_items` | `cost` | Giá vốn, quyết định Q-01 đang hiệu lực |
| `products` | `cost` | Giá vốn, quyết định Q-01 đang hiệu lực |

Nếu Q-01 thay đổi, danh sách này và bộ kiểm tra SQL của Backend phải cập nhật trong cùng một Pull Request.

---

## 5. Luồng truy xuất

```mermaid
flowchart TB
    Q["Câu hỏi độc lập tiếng Việt"] --> EMB["Nhúng vector câu hỏi"]
    EMB --> C1["Top 15 dòng cột<br/>schema_metadata"]
    EMB --> C2["Top 3 ví dụ<br/>few_shot_examples"]
    C1 --> G["Gom theo bảng, tính điểm bảng"]
    G --> X["Mở rộng: dòng mức bảng, cột khóa nối,<br/>created_ym và đường nối bảng"]
    X --> D["Áp danh sách chặn phía server"]
    C2 --> F["Lọc ngưỡng tương đồng và đa dạng hóa"]
    D --> OUT["RetrievalContext"]
    F --> OUT
```

1. **Đầu vào:** `question` là câu hỏi độc lập. Với câu hỏi nối tiếp như "Còn tháng 8 thì sao?", Planner của Vũ viết lại thành câu đầy đủ "Doanh thu thuần tháng 8/2025 theo danh mục sản phẩm" trước khi gọi tầng truy xuất. Tầng truy xuất không tự đọc lịch sử hội thoại.
2. **Truy xuất cột:** Lấy 15 dòng mức cột có khoảng cách cosine nhỏ nhất trong số dòng được phép:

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

3. **Gom theo bảng:** Điểm của bảng bằng điểm cao nhất trong các cột của bảng đó. Bảng có điểm thấp hơn `min_table_score`, giá trị khởi đầu `0,30`, bị loại.
4. **Mở rộng ngữ cảnh** cho mỗi bảng được chọn:
   - Thêm dòng mức bảng để có mô tả và đơn vị bản ghi.
   - Thêm khóa chính, các khóa ngoại và cột `created_ym` nếu bảng có phân vùng, đánh dấu `score = None` để phân biệt với cột được truy xuất.
   - Nếu hai bảng được chọn không nối trực tiếp, tìm đường nối ngắn nhất trên đồ thị khóa ngoại tại mục 5.1 và thêm bảng trung gian cùng các cột khóa của nó.
5. **Áp danh sách chặn** tại mục 4 lần cuối trước khi trả kết quả.
6. **Truy xuất ví dụ mẫu:** Lấy tối đa 10 ứng viên từ `few_shot_examples` với `is_verified = true`, loại ứng viên có độ tương đồng dưới `min_example_score`, giá trị khởi đầu `0,50`, rồi chọn 3 ví dụ bằng Maximal Marginal Relevance với hệ số `0,7` để tránh ba ví dụ gần như giống nhau.
7. **Cờ độ tin cậy thấp:** Đặt `low_confidence = true` khi không bảng nào vượt `min_table_score`. Ambiguity Detector có thể dùng cờ này để hỏi lại thay vì sinh SQL. Ngữ cảnh rỗng không phải lỗi.
8. **Định nghĩa chỉ số:** Bảng chỉ số M01 đến M29 và các quy ước QC-01 đến QC-10 có khoảng ba mươi mục, đủ nhỏ để đặt cố định trong system prompt của SQL Generator thay vì truy xuất theo vector. Thiết kế này không thêm bảng mới cho từ điển nghiệp vụ.

Các ngưỡng `min_table_score`, `min_example_score`, số lượng `top_k` là giá trị khởi đầu, sẽ hiệu chỉnh bằng chỉ số độ phủ truy xuất trong lần chạy đánh giá Sprint 2.

### 5.1. Đồ thị khóa ngoại dùng để nối bảng

Đồ thị tĩnh lấy từ sơ đồ quan hệ tại `data_model.md` mục 3.1:

| Cạnh nối | Bội số | Ghi chú gửi kèm cho mô hình |
| :--- | :--- | :--- |
| `order_items.order_id = orders.order_id` | Nhiều đến một | Không dùng `SUM(orders.num_of_item)` sau khi nối, đếm đơn bằng `COUNT(DISTINCT order_id)` |
| `order_items.product_id = products.id` | Nhiều đến một | |
| `order_items.user_id = users.id` | Nhiều đến một | |
| `order_items.inventory_item_id = inventory_items.id` | Một đến một | Chỉ dùng khi cần thông tin tồn kho của đơn vị đã bán |
| `orders.user_id = users.id` | Nhiều đến một | |
| `inventory_items.product_id = products.id` | Nhiều đến một | |
| `inventory_items.product_distribution_center_id = distribution_centers.id` | Nhiều đến một | Dùng cho câu hỏi tồn kho theo kho |
| `products.distribution_center_id = distribution_centers.id` | Nhiều đến một | Dùng cho câu hỏi đơn bán theo kho phụ trách |
| `events.user_id = users.id` | Nhiều đến một | `events.user_id` có thể rỗng, đếm phiên bằng `session_id` |

---

## 6. Hợp đồng giao diện với Context Adapter

Phần này là hợp đồng giữa Issue #4 và Issue #18. Vũ triển khai bộ chuyển đổi ngữ cảnh trong LangGraph dựa trên kiểu dữ liệu dưới đây. Mai triển khai lớp thực thi `ContextRetriever` bằng LlamaIndex. Mọi thay đổi tên trường phải cập nhật tài liệu này trước khi sửa mã.

### 6.1. Kiểu dữ liệu và giao thức

```python
from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, Protocol

Role = Literal["analyst", "admin"]
Difficulty = Literal["easy", "medium", "hard"]


@dataclass(frozen=True, slots=True)
class RetrievalRequest:
    question: str  # Câu hỏi độc lập tiếng Việt do Planner viết lại
    role: Role  # Lấy từ JWT đã xác minh, không lấy từ nội dung câu hỏi
    conversation_id: str | None = None  # Chỉ dùng để ghi log và truy vết
    top_k_columns: int = 15
    top_k_examples: int = 3


@dataclass(frozen=True, slots=True)
class ColumnContext:
    column_name: str
    data_type: str  # INT64, FLOAT64, STRING, TIMESTAMP
    business_name_vi: str
    description_vi: str
    sample_values: tuple[str, ...]
    score: float | None  # None khi cột được thêm ở bước mở rộng


@dataclass(frozen=True, slots=True)
class TableContext:
    table_name: str  # Ví dụ "order_items"
    fq_name: str  # "querypilot-data01.thelook_ecommerce_dw.order_items"
    business_name_vi: str
    description_vi: str
    partition_column: str | None  # "created_ym" hoặc None
    columns: tuple[ColumnContext, ...]
    score: float


@dataclass(frozen=True, slots=True)
class JoinHint:
    left: str  # "order_items.product_id"
    right: str  # "products.id"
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
    retriever_version: str  # Ví dụ "rag-1.0+text-embedding-3-small"
    latency_ms: int

    def to_prompt_block(self) -> str:
        """Dựng khối văn bản ngữ cảnh ổn định để chèn vào prompt của SQL Generator."""
        raise NotImplementedError


class RetrievalUnavailableError(RuntimeError):
    """Không kết nối được kho vector hoặc dịch vụ embedding."""


class ContextRetriever(Protocol):
    async def aretrieve(self, request: RetrievalRequest) -> RetrievalContext: ...


class SchemaIndexer(Protocol):
    async def areindex(self, schema_id: str) -> None: ...
```

### 6.2. Cam kết hành vi

| Mã | Cam kết | Bên chịu trách nhiệm |
| :--- | :--- | :--- |
| RAG-C01 | `RetrievalContext` không bao giờ chứa cột trong danh sách chặn tại mục 4 hoặc cột có `is_allowed = false` | Mai |
| RAG-C02 | `fq_name` luôn ở dạng đầy đủ `querypilot-data01.thelook_ecommerce_dw.<tên_bảng>` khớp bộ kiểm tra nguồn của Backend | Mai |
| RAG-C03 | Ngữ cảnh rỗng hoặc độ tin cậy thấp trả `RetrievalContext` bình thường với `low_confidence = true`, không ném lỗi | Mai |
| RAG-C04 | Lỗi hạ tầng ném `RetrievalUnavailableError`. Context Adapter chuyển lượt sang `failed` với mã `INTERNAL_ERROR` theo `api_spec.md`, không sinh SQL khi thiếu ngữ cảnh | Mai ném lỗi, Vũ xử lý |
| RAG-C05 | `to_prompt_block()` cho cùng đầu vào luôn trả cùng chuỗi, sắp xếp bảng theo điểm giảm dần rồi theo tên để prompt ổn định | Mai |
| RAG-C06 | Câu hỏi truyền vào là câu hỏi độc lập. Viết lại câu hỏi nối tiếp là trách nhiệm của Planner | Vũ |
| RAG-C07 | Thời gian phản hồi mục tiêu phân vị 95 dưới `500 ms`, gồm một lần gọi embedding và hai truy vấn pgvector. Vector của câu hỏi được lưu đệm theo nội dung câu hỏi | Mai |
| RAG-C08 | Sau `PATCH /admin/schema` thành công, Backend gọi `SchemaIndexer.areindex(id)` để lượt plan kế tiếp dùng metadata mới | Vũ gọi, Mai triển khai |

### 6.3. Cách dùng trong Context Adapter

```python
async def context_node(state: dict, retriever: ContextRetriever) -> dict:
    try:
        ctx = await retriever.aretrieve(
            RetrievalRequest(
                question=state["standalone_question"],
                role=state["role"],
                conversation_id=state["conversation_id"],
            )
        )
    except RetrievalUnavailableError:
        return {"status": "failed", "error": {"code": "INTERNAL_ERROR"}}
    return {"retrieval": ctx, "low_confidence": ctx.low_confidence}
```

Tên khóa trong `state` chỉ minh họa, Vũ chốt cấu trúc trạng thái LangGraph tại Issue #18.

### 6.4. Lựa chọn tích hợp LlamaIndex

Lớp thực thi dùng hai bộ truy xuất tự viết kế thừa `BaseRetriever` của LlamaIndex, truy vấn trực tiếp hai bảng trên bằng câu lệnh pgvector và trả về `NodeWithScore`, đồng thời dùng lớp trừu tượng embedding của LlamaIndex để đổi mô hình qua cấu hình.

Thiết kế không dùng `PGVectorStore` có sẵn vì lớp này tự tạo và quản lý bảng riêng với cấu trúc cột cố định. Nếu dùng sẽ phải lưu hai bản metadata, làm lệch nguồn sự thật tại `data_model.md` mục 6 và trang quản trị schema của Admin, đồng thời mất khả năng lọc theo `is_allowed` của dòng mức bảng.

---

## 7. Chỉ số chất lượng truy xuất

Các chỉ số được tính trong cùng lần chạy của `evaluation_plan.md`, dựa trên `tables_used` và các cột xuất hiện trong đáp án chuẩn:

| Chỉ số | Cách tính | Chỉ tiêu đề xuất |
| :--- | :--- | ---: |
| Độ phủ bảng | Tỷ lệ bảng trong `tables_used` có mặt trong `RetrievalContext.tables` | Từ `95%` |
| Độ phủ cột | Tỷ lệ cột được đáp án chuẩn tham chiếu có mặt trong ngữ cảnh | Từ `90%` |
| Độ gọn | Số bảng trung bình trong ngữ cảnh | Không quá `4` |
| Tỷ lệ có ví dụ liên quan | Tỷ lệ câu hỏi có ít nhất một ví dụ mẫu dùng chung bảng với đáp án chuẩn | Theo dõi, chưa đặt chỉ tiêu |
| Vi phạm quyền | Số lần ngữ cảnh chứa cột bị chặn | Bắt buộc bằng `0` |

---

## 8. Kế hoạch triển khai

| Thời gian | Đầu việc | Phụ trách |
| :--- | :--- | :--- |
| `05-12-2026` | Chốt tài liệu này và hợp đồng mục 6 với Vũ | Mai, Vũ |
| `09-12` đến `10-12-2026` | Kịch bản nạp `schema_metadata`, bộ khởi tạo khoảng 25 ví dụ mẫu, chỉ mục HNSW trên Supabase | Mai |
| `10-12` đến `12-12-2026` | Lớp `ContextRetriever` và `SchemaIndexer` bằng LlamaIndex, kiểm thử đơn vị với kho vector giả cho RAG-C01 đến RAG-C05 | Mai |
| `12-12` đến `14-12-2026` | Cắm vào Context Adapter, chạy bộ đánh giá thủ công và hiệu chỉnh ngưỡng | Mai, Vũ |
| `15-12` đến `17-12-2026` | Luồng đề xuất ví dụ mẫu từ phản hồi người dùng ở P1 | Mai, Vũ |

---

## 9. Câu hỏi mở

| Mã | Nội dung | Người chốt |
| :--- | :--- | :--- |
| R-01 | Chọn nhà cung cấp mô hình embedding cùng quyết định mô hình ngôn ngữ trong ADR 001. Nếu không dùng `text-embedding-3-small`, cần mô hình đa ngôn ngữ có đầu ra 1536 chiều hoặc migration kích thước vector | Vũ, Thành |
| R-02 | Bảng `schema_metadata` chưa có cột đánh dấu cần nhúng lại tại mục 3.4. Đề xuất dùng `updated_at` lớn hơn thời điểm nhúng gần nhất ghi trong log, hoặc bổ sung cột qua cập nhật `data_model.md` nếu nhóm đồng ý | Mai, Vũ |
