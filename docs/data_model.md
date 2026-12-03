# 🗄️ Data Model & Dataset Specification — QueryPilot (`DATA-01`)

- **Phiên bản:** `v1.0` (`04/12/2026`)
- **Phụ trách:** **Mai** (`@meo225` — QA Lead + Data/RAG Dev)
- **Liên kết Issue:** [`QueryPilot-BE#1`](https://github.com/thanhpro82/QueryPilot-BE/issues/1)
- **Domain chốt:** **TheLook E-Commerce** — Sàn Thương mại Điện tử Thời trang, Kho vận & Hành vi Web (`bigquery-public-data.thelook_ecommerce`)
- **Đối tượng sử dụng tài liệu này:**
  - **Hân (`@Nghanle05` — BA & FE):** Bám sát bảng, cột, miền giá trị và quy tắc nghiệp vụ tại Mục 3 & Mục 5 để viết `docs/business_glossary.md`, `docs/user_stories.md`, `docs/user_journey.md` và dựng UI quản trị Schema/Logs.
  - **Vũ (`@thmvu` — Tech Lead & BE):** Bám sát cấu trúc BigQuery (Mục 3, 4) và lược đồ PostgreSQL/Supabase (Mục 6) để viết `docs/architecture_diagram.md`, `docs/api_spec.md`, `docs/safety_and_hitl.md` và cài đặt FastAPI + LangGraph + BigQuery Adapter.
  - **Mai (`@meo225` — QA & Data/RAG):** Làm gốc cho `docs/evaluation_plan.md`, tầng `LlamaIndex` (`pgvector`) và `dbt` Semantic Layer ở Sprint 3.

---

## 1. Kết quả Khảo sát Dataset & Lý do Chốt Domain

Nhóm đã khảo sát **6 bộ dữ liệu doanh nghiệp** trong lĩnh vực Bán lẻ / Thương mại điện tử để đối chiếu với yêu cầu của đề tài `DATA-01` (nhiều bảng có quan hệ `JOIN`, đầy đủ nghiệp vụ **Bán hàng + Tồn kho + Vận hành**, quy mô hàng triệu dòng để thể hiện rõ năng lực Data Warehouse và đo `bytes scanned` trên Google BigQuery):

| Bộ dữ liệu ứng viên | Nguồn gốc | Quy mô | Điểm mạnh | Hạn chế với đề tài `DATA-01` | Quyết định |
| :--- | :--- | :--- | :--- | :--- | :---: |
| **Dunnhumby — The Complete Journey** | Dữ liệu thật | 8 bảng (~847 MB) | Có doanh thu, cửa hàng, nhân khẩu học, khuyến mãi | Không có cột ngày chuẩn (`day` dạng số nguyên), không có tồn kho/vận chuyển | ❌ Loại |
| **H&M Personalized Fashion** | Dữ liệu thật | 4 bảng + ảnh (34,56 GB) | Giao dịch thời trang thật, >1,3 triệu khách | Quá ít bảng quan hệ (`JOIN` đơn giản), thiếu tồn kho và vận hành kho | ❌ Loại |
| **Corporación Favorita** | Dữ liệu thật | 8 bảng (~480 MB) | Có cửa hàng, ngày lễ, hàng trả lại | Thiếu giá bán (`unit_sales` chỉ có số lượng), không tính được doanh thu/lợi nhuận | ❌ Loại |
| **Instacart Market Basket** | Dữ liệu thật | 6 bảng (~32M dòng) | Quy mô rất lớn, hành vi giỏ hàng lặp lại | Không có giá bán, không có địa lý, không có tồn kho | ❌ Loại |
| **Contoso Retail DW** | Mô phỏng | 6 bảng (1–24M dòng) | Chuẩn Star Schema, có tồn kho & giá vốn | Phải tự sinh CSV/Parquet và tự upload thủ công lên GCP | ❌ Dự phòng |
| **TheLook E-Commerce** | Mô phỏng (Google Looker) | **7 bảng (~3,2+ triệu dòng, ~450–600 MB)** | **Sẵn có trên Google BigQuery**, phủ trọn vòng đời: Truy cập Web → Đặt hàng → Giao vận → Hoàn trả → Tồn kho → Kho phân phối; có đủ `sale_price`, `cost`, `retail_price`, `TIMESTAMP` | Dữ liệu mô phỏng (không chứa PII thật — lại là ưu điểm về an toàn demo) | ✅ **CHỌN** |

### 4 Lý do TheLook E-Commerce khớp 100% với Pitch Deck & PRD:
1. **Phủ trọn bài toán "Bán hàng & Tồn kho":** Giải quyết trực tiếp các câu hỏi nghiệp vụ trong Pitch Deck (doanh thu theo khu vực/quý, lợi nhuận gộp, cảnh báo sản phẩm sắp hết tồn kho, tỷ lệ hoàn trả, phễu chuyển đổi web).
2. **Quan hệ `JOIN` giàu ngữ nghĩa (7 bảng):** Hỗ trợ đầy đủ câu hỏi từ Dễ (1 bảng) đến Trung bình (`JOIN` 2–3 bảng) và Khó (`JOIN` 4–5 bảng, CTE, Window Functions, Cohort/Funnel) cho bộ 50 câu **Spider-like Eval**.
3. **Quy mô >3,2 triệu dòng natively trên BigQuery:** Riêng bảng `events` (~2,43 triệu dòng) và `inventory_items` (~490 nghìn dòng) đủ lớn để tạo sự chênh lệch rõ rệt về `totalBytesProcessed` giữa truy vấn có lọc Partition và truy vấn quét toàn bảng (`Full Scan`) khi kiểm chứng cổng **HITL** và `maximum_bytes_billed`.
4. **Hỗ trợ thiết kế `dbt` Semantic Layer ở P1:** Cấu trúc 7 bảng giao dịch (OLTP-like) rất tự nhiên khi chuẩn hóa thành Star Schema (`fct_*`, `dim_*`) bằng `dbt` ở Sprint 3.

---

## 2. Kiến trúc Lưu trữ 2 Tầng (Dual-Database Architecture)

Hệ thống QueryPilot tách bạch rõ ràng 2 tầng dữ liệu để đảm bảo **Read-Only tuyệt đối** trên kho dữ liệu phân tích và **tốc độ phản hồi thấp** cho trạng thái ứng dụng:

```mermaid
flowchart LR
    subgraph APP["Tầng 1: Supabase PostgreSQL + pgvector (Read/Write)"]
        A1["Supabase Auth (auth.users)"]
        A2["App State (user_profiles, chat_sessions, chat_messages, hitl_approvals)"]
        A3["Audit & Config (query_audit_logs, system_settings)"]
        A4["RAG Vector Store (schema_metadata, few_shot_examples)"]
        A5["LangGraph Checkpointer (checkpoints*)"]
    end

    subgraph DW["Tầng 2: Google BigQuery (READ-ONLY cho Agent)"]
        B1["Source Public: bigquery-public-data.thelook_ecommerce"]
        B2["Project DW: querypilot-data01.thelook_ecommerce_dw\n(7 bảng đã PARTITION / CLUSTER)"]
        B3["P1 dbt Marts: querypilot-data01.thelook_marts\n(Star Schema & Semantic Metrics)"]
        B1 -.->|"CTAS 1 lần"| B2
        B2 -.->|"dbt run (Sprint 3)"| B3
    end

    BE["QueryPilot-BE (FastAPI + LangGraph + LlamaIndex)"]
    BE <-->|"Read/Write (Service Role / Pooler)"| APP
    BE -->|"dry_run + SELECT ONLY (IAM Read-Only SA)"| B2
    BE -.->|"P1 SELECT ONLY"| B3
```

---

## 3. Mô hình Dữ liệu Kho Phân tích (Google BigQuery — `thelook_ecommerce_dw`)

### 3.1. Sơ đồ Thực thể Quan hệ (ERD — BigQuery)

```mermaid
erDiagram
    distribution_centers ||--o{ products : "phân phối (distribution_center_id)"
    distribution_centers ||--o{ inventory_items : "lưu kho (product_distribution_center_id)"
    products ||--o{ inventory_items : "nhập tồn kho (product_id)"
    products ||--o{ order_items : "được mua (product_id)"
    inventory_items ||--o| order_items : "xuất bán (inventory_item_id)"
    users ||--o{ orders : "đặt hàng (user_id)"
    users ||--o{ order_items : "mua hàng (user_id)"
    users ||--o{ events : "tương tác web (user_id, nullable)"
    orders ||--|{ order_items : "gồm chi tiết (order_id)"

    distribution_centers {
        INT64 id PK
        STRING name
        FLOAT64 latitude
        FLOAT64 longitude
    }

    products {
        INT64 id PK
        FLOAT64 cost
        STRING category
        STRING name
        STRING brand
        FLOAT64 retail_price
        STRING department
        STRING sku
        INT64 distribution_center_id FK
    }

    inventory_items {
        INT64 id PK
        INT64 product_id FK
        TIMESTAMP created_at
        INT64 created_ym
        TIMESTAMP sold_at
        FLOAT64 cost
        STRING product_category
        STRING product_name
        STRING product_brand
        FLOAT64 product_retail_price
        STRING product_department
        STRING product_sku
        INT64 product_distribution_center_id FK
    }

    users {
        INT64 id PK
        STRING first_name
        STRING last_name
        STRING email
        INT64 age
        STRING gender
        STRING state
        STRING street_address
        STRING postal_code
        STRING city
        STRING country
        FLOAT64 latitude
        FLOAT64 longitude
        STRING traffic_source
        TIMESTAMP created_at
        INT64 created_ym
    }

    orders {
        INT64 order_id PK
        INT64 user_id FK
        STRING status
        STRING gender
        TIMESTAMP created_at
        INT64 created_ym
        TIMESTAMP returned_at
        TIMESTAMP shipped_at
        TIMESTAMP delivered_at
        INT64 num_of_item
    }

    order_items {
        INT64 id PK
        INT64 order_id FK
        INT64 user_id FK
        INT64 product_id FK
        INT64 inventory_item_id FK
        STRING status
        TIMESTAMP created_at
        INT64 created_ym
        TIMESTAMP shipped_at
        TIMESTAMP delivered_at
        TIMESTAMP returned_at
        FLOAT64 sale_price
    }

    events {
        INT64 id PK
        INT64 user_id FK
        INT64 sequence_number
        STRING session_id
        TIMESTAMP created_at
        INT64 created_ym
        STRING ip_address
        STRING city
        STRING state
        STRING postal_code
        STRING browser
        STRING traffic_source
        STRING uri
        STRING event_type
    }
```

### 3.2. Tổng quan Quy mô & Chiến lược Phân vùng (Partition & Cluster)

> **Quyết định kỹ thuật quan trọng (Tương thích BigQuery Free Sandbox):** Trong môi trường BigQuery Sandbox, phân vùng theo kiểu `DATE(created_at)` bị Google áp cứng `partition_expiration_days = 60` làm mất toàn bộ dữ liệu lịch sử cũ hơn 60 ngày. Do đó, 5 bảng lớn được bổ sung cột số nguyên `created_ym` (`YYYYMM`, ví dụ `202509`) và phân vùng bằng **`PARTITION BY RANGE_BUCKET(created_ym, GENERATE_ARRAY(201901, 202801, 1))`** kết hợp **`CLUSTER BY`** — vừa bảo toàn **100% ~3,2+ triệu dòng lịch sử (2019–2026)**, vừa thực hiện **Partition Pruning thật theo tháng/quý/năm** khi chạy `dry_run`.

| STT | Tên bảng | Loại bảng | Quy mô ước tính | Phân vùng (`PARTITION BY`) | Gom cụm (`CLUSTER BY`) | Ghi chú hiệu năng |
| :-: | :--- | :--- | ---: | :--- | :--- | :--- |
| 1 | `events` | Fact (Web Log) | ~2.430.000 dòng | `RANGE_BUCKET(created_ym, ...)` | `event_type`, `traffic_source`, `user_id` | Bảng lớn nhất (~300 MB), dùng để kiểm chứng `dry_run` & HITL |
| 2 | `inventory_items` | Fact (Tồn kho) | ~490.000 dòng | `RANGE_BUCKET(created_ym, ...)` | `product_distribution_center_id`, `product_category`, `sold_at` | Mỗi dòng = 1 đơn vị hàng vật lý trong kho |
| 3 | `order_items` | Fact (Chi tiết đơn) | ~181.000 dòng | `RANGE_BUCKET(created_ym, ...)` | `status`, `product_id`, `user_id` | Bảng chính để tính **Doanh thu (`sale_price`)** |
| 4 | `orders` | Fact (Đơn hàng) | ~125.000 dòng | `RANGE_BUCKET(created_ym, ...)` | `status`, `user_id` | Mỗi dòng = 1 đơn hàng (header), không chứa cột tiền |
| 5 | `users` | Dimension | ~100.000 dòng | `RANGE_BUCKET(created_ym, ...)` | `country`, `state`, `traffic_source` | Hồ sơ nhân khẩu học & địa lý khách hàng |
| 6 | `products` | Dimension | ~29.120 dòng | Không cần | `department`, `category`, `brand` | Danh mục SKU thời trang |
| 7 | `distribution_centers` | Dimension | 10 dòng | Không cần | Không cần | 10 trung tâm phân phối tại Hoa Kỳ |

---

### 3.3. Đặc tả Chi tiết Từng Bảng & Cột trên BigQuery

#### 1) Bảng `orders` — Đơn hàng (Order Header)
- **Độ hạt (Grain):** 1 dòng = 1 đơn hàng của khách hàng.

| Tên cột | Kiểu BigQuery | Khóa / Null | Ý nghĩa nghiệp vụ (Tiếng Việt) | Giá trị mẫu / Lưu ý |
| :--- | :--- | :--- | :--- | :--- |
| `order_id` | `INT64` | PK, NOT NULL | Mã định danh duy nhất của đơn hàng | `1`, `2`, ... |
| `user_id` | `INT64` | FK → `users.id` | Mã khách hàng đặt đơn | `457`, `8921` |
| `status` | `STRING` | NOT NULL | Trạng thái hiện tại của đơn hàng | `'Complete'`, `'Processing'`, `'Shipped'`, `'Cancelled'`, `'Returned'` |
| `gender` | `STRING` | NULLABLE | Giới tính người đặt hàng | `'M'` (Nam), `'F'` (Nữ) |
| `created_at` | `TIMESTAMP` | NOT NULL | Thời điểm tạo đơn hàng (UTC) | `2024-06-15 10:23:00 UTC` |
| `created_ym` | `INT64` | NOT NULL | Tháng tạo đơn dạng số nguyên `YYYYMM` — **Cột Partition** | `202509` (Dùng lọc Partition Pruning) |
| `returned_at` | `TIMESTAMP` | NULLABLE | Thời điểm hoàn trả hàng (nếu có) | `NULL` nếu không trả hàng |
| `shipped_at` | `TIMESTAMP` | NULLABLE | Thời điểm bàn giao vận chuyển | `NULL` nếu đơn bị hủy trước khi giao |
| `delivered_at` | `TIMESTAMP` | NULLABLE | Thời điểm giao hàng thành công | Chỉ có giá trị khi đã giao |
| `num_of_item` | `INT64` | NOT NULL | Tổng số mặt hàng trong đơn | `1` đến `4` |

#### 2) Bảng `order_items` — Chi tiết Đơn hàng (Order Line Items)
- **Độ hạt (Grain):** 1 dòng = 1 sản phẩm (1 đơn vị vật lý) trong một đơn hàng. **Đây là bảng nguồn chính để tính Doanh thu.**

| Tên cột | Kiểu BigQuery | Khóa / Null | Ý nghĩa nghiệp vụ (Tiếng Việt) | Giá trị mẫu / Lưu ý |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `INT64` | PK, NOT NULL | Mã dòng chi tiết đơn hàng | `10001` |
| `order_id` | `INT64` | FK → `orders.order_id` | Mã đơn hàng cha | Dùng để gom nhóm theo đơn |
| `user_id` | `INT64` | FK → `users.id` | Mã khách hàng | Khớp với `orders.user_id` |
| `product_id` | `INT64` | FK → `products.id` | Mã sản phẩm (SKU) | Dùng để `JOIN` bảng `products` |
| `inventory_item_id` | `INT64` | FK → `inventory_items.id` | Mã đơn vị hàng tồn kho đã xuất bán | Quan hệ 1–1 với `inventory_items` đã bán |
| `status` | `STRING` | NOT NULL | Trạng thái xử lý của từng mặt hàng | `'Complete'`, `'Processing'`, `'Shipped'`, `'Cancelled'`, `'Returned'` |
| `created_at` | `TIMESTAMP` | NOT NULL | Thời điểm phát sinh dòng đơn hàng (UTC) | Dùng lọc chi tiết đến ngày/giờ |
| `created_ym` | `INT64` | NOT NULL | Tháng phát sinh dạng số nguyên `YYYYMM` — **Cột Partition** | `202507` đến `202509` (Quý 3/2025) |
| `shipped_at` | `TIMESTAMP` | NULLABLE | Thời điểm xuất kho giao vận | `NULL` nếu chưa giao hoặc bị hủy |
| `delivered_at` | `TIMESTAMP` | NULLABLE | Thời điểm khách nhận được hàng | Dùng tính thời gian giao hàng (`Lead Time`) |
| `returned_at` | `TIMESTAMP` | NULLABLE | Thời điểm khách trả lại mặt hàng | `NOT NULL` khi `status = 'Returned'` |
| `sale_price` | `FLOAT64` | NOT NULL | **Giá bán thực tế (USD)** của mặt hàng | Đơn vị: USD. Luôn dùng cột này tính doanh thu |

#### 3) Bảng `inventory_items` — Hàng tồn kho Vật lý
- **Độ hạt (Grain):** 1 dòng = 1 đơn vị sản phẩm vật lý nhập vào trung tâm phân phối.

| Tên cột | Kiểu BigQuery | Khóa / Null | Ý nghĩa nghiệp vụ (Tiếng Việt) | Giá trị mẫu / Lưu ý |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `INT64` | PK, NOT NULL | Mã định danh từng đơn vị tồn kho | `500123` |
| `product_id` | `INT64` | FK → `products.id` | Mã sản phẩm tương ứng | `14235` |
| `created_at` | `TIMESTAMP` | NOT NULL | Thời điểm nhập kho (UTC) | Dùng tính tuổi tồn kho (`Inventory Age`) |
| `created_ym` | `INT64` | NOT NULL | Tháng nhập kho dạng số nguyên `YYYYMM` — **Cột Partition** | `202509` |
| `sold_at` | `TIMESTAMP` | NULLABLE | Thời điểm đã bán ra khỏi kho | **`IS NULL` = Hàng đang tồn kho sẵn bán!** |
| `cost` | `FLOAT64` | NOT NULL | Giá vốn nhập hàng (COGS, USD) | Dùng tính Lợi nhuận gộp |
| `product_category` | `STRING` | NULLABLE | Danh mục sản phẩm *(phi chuẩn hóa)* | `'Jeans'`, `'Tops & Tees'`, ... |
| `product_name` | `STRING` | NULLABLE | Tên sản phẩm *(phi chuẩn hóa)* | Tiện truy vấn nhanh không cần `JOIN products` |
| `product_brand` | `STRING` | NULLABLE | Thương hiệu *(phi chuẩn hóa)* | `'Calvin Klein'`, `'Carhartt'`, ... |
| `product_retail_price` | `FLOAT64` | NULLABLE | Giá bán lẻ niêm yết *(phi chuẩn hóa, USD)* | |
| `product_department` | `STRING` | NULLABLE | Ngành hàng *(phi chuẩn hóa)* | `'Men'`, `'Women'` |
| `product_sku` | `STRING` | NULLABLE | Mã SKU *(phi chuẩn hóa)* | Chuỗi hex 32 ký tự |
| `product_distribution_center_id` | `INT64` | FK → `distribution_centers.id` | Mã trung tâm phân phối đang giữ hàng | `1` đến `10` |

#### 4) Bảng `products` — Danh mục Sản phẩm
- **Độ hạt (Grain):** 1 dòng = 1 mã sản phẩm (SKU).

| Tên cột | Kiểu BigQuery | Khóa / Null | Ý nghĩa nghiệp vụ (Tiếng Việt) | Giá trị mẫu / Lưu ý |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `INT64` | PK, NOT NULL | Mã định danh sản phẩm | `1` đến `29120` |
| `cost` | `FLOAT64` | NOT NULL | Giá vốn tiêu chuẩn (USD) | |
| `category` | `STRING` | NOT NULL | Danh mục sản phẩm (26 danh mục) | `'Intimates'`, `'Jeans'`, `'Tops & Tees'`, `'Outerwear & Coats'`, `'Dresses'`, `'Active'`, ... |
| `name` | `STRING` | NULLABLE | Tên đầy đủ của sản phẩm | |
| `brand` | `STRING` | NULLABLE | Tên thương hiệu thời trang | >2.700 thương hiệu |
| `retail_price` | `FLOAT64` | NOT NULL | Giá bán lẻ niêm yết (USD) | |
| `department` | `STRING` | NOT NULL | Phân khu giới tính / ngành hàng | `'Men'`, `'Women'` |
| `sku` | `STRING` | NOT NULL | Mã quản lý kho (Stock Keeping Unit) | |
| `distribution_center_id` | `INT64` | FK → `distribution_centers.id` | Kho phân phối phụ trách chính | `1` đến `10` |

#### 5) Bảng `distribution_centers` — Trung tâm Phân phối / Kho hàng
- **Độ hạt (Grain):** 1 dòng = 1 trung tâm phân phối (tổng cộng 10 kho tại Mỹ).

| Tên cột | Kiểu BigQuery | Khóa / Null | Ý nghĩa nghiệp vụ (Tiếng Việt) | Giá trị mẫu / Lưu ý |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `INT64` | PK, NOT NULL | Mã kho phân phối | `1` đến `10` |
| `name` | `STRING` | NOT NULL | Tên kho / thành phố đặt kho | `'Memphis TN'`, `'Chicago IL'`, `'Houston TX'`, `'Los Angeles CA'`, `'New Orleans LA'`, `'Port Authority of New York/New Jersey NY/NJ'`, `'Philadelphia PA'`, `'Mobile AL'`, `'Charleston SC'`, `'Savannah GA'` |
| `latitude` | `FLOAT64` | NOT NULL | Vĩ độ địa lý của kho | |
| `longitude` | `FLOAT64` | NOT NULL | Kinh độ địa lý của kho | Khi dùng `ST_GEOGPOINT(longitude, latitude)`, kinh độ đứng trước |

#### 6) Bảng `users` — Hồ sơ Khách hàng
- **Độ hạt (Grain):** 1 dòng = 1 tài khoản khách hàng đã đăng ký.

| Tên cột | Kiểu BigQuery | Khóa / Null | Ý nghĩa nghiệp vụ (Tiếng Việt) | Giá trị mẫu / Lưu ý |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `INT64` | PK, NOT NULL | Mã định danh khách hàng | `1` đến `100000` |
| `first_name` | `STRING` | NULLABLE | Tên khách hàng *(PII mô phỏng)* | Hạn chế trả ra bảng kết quả nếu không yêu cầu |
| `last_name` | `STRING` | NULLABLE | Họ khách hàng *(PII mô phỏng)* | |
| `email` | `STRING` | NULLABLE | Địa chỉ email *(PII mô phỏng)* | |
| `age` | `INT64` | NULLABLE | Độ tuổi khách hàng | Thường từ `12` đến `70` |
| `gender` | `STRING` | NULLABLE | Giới tính | `'M'`, `'F'` |
| `state` | `STRING` | NULLABLE | Bang / Tỉnh thành | `'California'`, `'Texas'`, `'Guangdong'`, ... |
| `street_address` | `STRING` | NULLABLE | Địa chỉ đường phố | |
| `postal_code` | `STRING` | NULLABLE | Mã bưu chính | |
| `city` | `STRING` | NULLABLE | Thành phố | |
| `country` | `STRING` | NULLABLE | Quốc gia | `'China'`, `'United States'`, `'Brasil'`, `'South Korea'`, `'France'`, `'United Kingdom'`, `'Germany'`, `'Spain'`, `'Japan'`, ... |
| `latitude` | `FLOAT64` | NULLABLE | Vĩ độ khách hàng | |
| `longitude` | `FLOAT64` | NULLABLE | Kinh độ khách hàng | |
| `traffic_source` | `STRING` | NULLABLE | Kênh tiếp thị mang khách đến đăng ký | `'Search'`, `'Organic'`, `'Facebook'`, `'Email'`, `'Display'` |
| `created_at` | `TIMESTAMP` | NOT NULL | Thời điểm đăng ký tài khoản (UTC) | Dùng tính Khách hàng mới / Cohort |
| `created_ym` | `INT64` | NOT NULL | Tháng đăng ký dạng số nguyên `YYYYMM` — **Cột Partition** | `202509` |

#### 7) Bảng `events` — Nhật ký Hành vi Web (Clickstream)
- **Độ hạt (Grain):** 1 dòng = 1 hành động (page view / sự kiện) trong một phiên truy cập web.

| Tên cột | Kiểu BigQuery | Khóa / Null | Ý nghĩa nghiệp vụ (Tiếng Việt) | Giá trị mẫu / Lưu ý |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `INT64` | PK, NOT NULL | Mã định danh sự kiện | |
| `user_id` | `INT64` | FK → `users.id`, **NULLABLE** | Mã khách hàng nếu đã đăng nhập | **`NULL` nếu là khách vãng lai (chưa đăng nhập)** |
| `sequence_number` | `INT64` | NOT NULL | Thứ tự bước trong phiên truy cập | `1`, `2`, `3`, ... |
| `session_id` | `STRING` | NOT NULL | Mã phiên truy cập (UUID) | Dùng đếm tổng số phiên (`COUNT(DISTINCT session_id)`) |
| `created_at` | `TIMESTAMP` | NOT NULL | Thời điểm phát sinh sự kiện (UTC) | Dùng lọc chi tiết theo ngày/giờ |
| `created_ym` | `INT64` | NOT NULL | Tháng phát sinh sự kiện dạng `YYYYMM` — **Cột Partition** | Luôn lọc theo cột này để giảm mạnh `bytes scanned` |
| `ip_address` | `STRING` | NULLABLE | Địa chỉ IP truy cập | |
| `city` | `STRING` | NULLABLE | Thành phố của người truy cập | |
| `state` | `STRING` | NULLABLE | Bang / Tỉnh thành | |
| `postal_code` | `STRING` | NULLABLE | Mã bưu chính | |
| `browser` | `STRING` | NULLABLE | Trình duyệt sử dụng | `'Chrome'`, `'Safari'`, `'Firefox'`, `'IE'`, `'Other'` |
| `traffic_source` | `STRING` | NULLABLE | Nguồn lưu lượng của phiên | `'Adwords'`, `'Email'`, `'Facebook'`, `'Organic'`, `'YouTube'` |
| `uri` | `STRING` | NULLABLE | Đường dẫn trang web truy cập | `'/product/123'`, `'/cart'`, `'/purchase'` |
| `event_type` | `STRING` | NOT NULL | Loại hành động trong phễu chuyển đổi | `'home'`, `'department'`, `'product'`, `'cart'`, `'purchase'`, `'cancel'` |

---

## 4. Thiết lập BigQuery, Kiểm chứng `dry_run` & Ngưỡng Kiểm soát Chi phí

### 4.1. Nạp dữ liệu & Thiết lập Partition/Cluster trên Google BigQuery
- **Script khởi tạo chuẩn:** Xem file [`scripts/bq_setup_thelook.sql`](../scripts/bq_setup_thelook.sql).
- **Dataset nguồn:** `bigquery-public-data.thelook_ecommerce`
- **GCP Project & Dataset đích đã khởi tạo thật:** **`querypilot-data01.thelook_ecommerce_dw`** (vùng lưu trữ `US`).
- **Phân quyền IAM cho Service Account của QueryPilot-BE (Nguyên tắc Quyền tối thiểu):**
  - Cấp quyền `roles/bigquery.dataViewer` **chỉ trên dataset `thelook_ecommerce_dw`** (và `thelook_marts` ở P1) → Đảm bảo Read-Only tuyệt đối ở tầng DB.
  - Cấp quyền `roles/bigquery.jobUser` ở mức project `querypilot-data01` → Cho phép chạy `dry_run` và thực thi `SELECT` job.
  - **Không cấp** `dataEditor`, `dataOwner`, hay `admin` cho Service Account chạy runtime.

### 4.2. Kết quả Thực nghiệm Kiểm chứng `totalBytesProcessed` (`dry_run`) trên `querypilot-data01`

Đã chạy thực nghiệm 3 câu truy vấn chuẩn trong [`scripts/bq_setup_thelook.sql`](../scripts/bq_setup_thelook.sql) trực tiếp trên dataset **`querypilot-data01.thelook_ecommerce_dw`** để đo lường chính xác `totalBytesProcessed` cho 3 mức cổng chi phí:

| Kịch bản kiểm chứng | Mô tả truy vấn | Đặc điểm quét | Kết quả `dry_run` thực tế (`querypilot-data01`) | Hành vi hệ thống đề xuất |
| :--- | :--- | :--- | :---: | :--- |
| **Case A — Nhẹ (Partition Pruning)** | Doanh thu thuần & số đơn theo danh mục trong Quý 3/2025 (`WHERE oi.created_ym BETWEEN 202507 AND 202509`) | Chỉ đọc đúng 3 partition tháng của `order_items` + `products` | **`1,002.13 KB`** (~`0.98 MB`) | ✅ **Auto-run** (`< 50 MB` — Chạy thẳng) |
| **Case B — Trung bình (Quét phễu Web)** | Phân tích phễu chuyển đổi `events` theo `traffic_source` & `event_type` toàn thời gian (4 cột) | Quét ~2,43 triệu dòng trên 4 cột của `events` | **`145.52 MB`** | ⚠️ **Kích hoạt HITL** (`50 – 200 MB` — Hiện SQL + bytes ước tính, chờ duyệt) |
| **Case C — Nặng (Full Table Scan)** | Truy vấn chi tiết nhiều cột chuỗi (`session_id`, `ip_address`, `uri`, `browser`, ...) trên toàn bộ `events` `LEFT JOIN users` không lọc Partition | Quét toàn bộ bảng `events` + `users` (không tận dụng partition pruning) | **`295.92 MB`** | 🛑 **Chặn vượt trần** (`> 200 MB` — Chặn bởi `maximum_bytes_billed` & gợi ý thêm lọc `created_ym`) |

> **Đề xuất ngưỡng mặc định cho Vũ chốt trong `docs/safety_and_hitl.md`** *(đã kiểm chứng khớp hoàn hảo với số đo thực tế trên `querypilot-data01`, có thể cấu hình động trong bảng `system_settings` bởi Admin)*:
> - **Chạy thẳng (Auto-run):** `totalBytesProcessed < 50 MB` (`52,428,800` bytes) → *Case A (`0.98 MB`) đi qua mượt.*
> - **Bắt buộc duyệt HITL:** `50 MB <= totalBytesProcessed <= 200 MB` → *Case B (`145.52 MB`) kích hoạt thẻ xác nhận HITL.*
> - **Chặn cứng (`maximum_bytes_billed`):** `totalBytesProcessed > 200 MB` (`209,715,200` bytes) → *Case C (`295.92 MB`) bị chặn an toàn.*

---

## 5. Quy tắc Nghiệp vụ & Các "Bẫy Dữ liệu" Cần Lưu Ý (Đầu vào cho BA & Agent Prompt)

Mục này giúp **Hân** chuẩn hóa `docs/business_glossary.md` và **Mai/Vũ** đưa vào System Prompt + Few-shot RAG để AI Agent **không sinh SQL sai ngữ nghĩa**:

1. **Tính Doanh thu (Revenue / GMV) luôn lấy từ `order_items.sale_price`:**
   - Bảng `orders` **không có cột tiền**. Không dùng `products.retail_price` để tính doanh thu thực tế.
   - Cần phân biệt rõ trong `business_glossary.md`:
     - **Tổng giá trị đặt hàng (GMV):** `SUM(order_items.sale_price)` trên mọi đơn (hoặc loại `Cancelled`).
     - **Doanh thu thuần (Net Revenue — khuyến nghị làm chuẩn mặc định):** `SUM(order_items.sale_price)` với điều kiện `order_items.status NOT IN ('Cancelled', 'Returned')` *(hoặc chỉ `status = 'Complete'` — Hân chốt thống nhất 1 công thức chuẩn trong `business_glossary.md`)*.
2. **Tính Lợi nhuận gộp (Gross Profit) & Biên lợi nhuận (Gross Margin):**
   - `JOIN order_items oi ON oi.inventory_item_id = ii.id` (hoặc `JOIN products p ON oi.product_id = p.id`).
   - `Gross Profit = SUM(oi.sale_price - ii.cost)`.
   - `Gross Margin (%) = SAFE_DIVIDE(SUM(oi.sale_price - ii.cost), SUM(oi.sale_price)) * 100`. *(Luôn dùng `SAFE_DIVIDE` của BigQuery để tránh lỗi chia cho 0).*
3. **Tính Hàng tồn kho hiện tại (Current Stock on Hand):**
   - Trong `inventory_items`, mỗi dòng là 1 đơn vị hàng vật lý. Hàng **đang còn trong kho** là các dòng có **`sold_at IS NULL`**.
   - Công thức số lượng tồn theo sản phẩm/kho: `COUNT(id)` với `WHERE sold_at IS NULL`.
   - Cảnh báo sắp hết hàng (`Low Stock`): nhóm theo `(product_id, product_distribution_center_id)` có `COUNT(id) < ngưỡng_cảnh_báo` (ví dụ `< 10` sản phẩm).
4. **Tránh nhân đôi số liệu (Fan-out) khi `JOIN orders` với `order_items`:**
   - Quan hệ `orders (1) — (N) order_items`. Khi `JOIN` 2 bảng này, **không dùng `SUM(orders.num_of_item)`** (sẽ bị nhân bản theo số dòng chi tiết), mà dùng `COUNT(order_items.id)` để đếm số sản phẩm bán ra và `COUNT(DISTINCT orders.order_id)` để đếm số đơn hàng.
5. **Xử lý `NULL` ở bảng `events`:**
   - `events.user_id` bị `NULL` với khách chưa đăng nhập. Khi tính lưu lượng truy cập hoặc tỷ lệ chuyển đổi phiên, phải đếm theo `COUNT(DISTINCT session_id)` thay vì `COUNT(DISTINCT user_id)`.
6. **Chuẩn cú pháp thời gian & Kích hoạt Partition Pruning trên BigQuery:**
   - Các cột thời điểm gốc đều là `TIMESTAMP` (UTC). Khi nhóm theo tháng/quý, dùng `DATE_TRUNC(DATE(created_at), MONTH)` hoặc `FORMAT_TIMESTAMP('%Y-%m', created_at)`.
   - **Bắt buộc hướng dẫn Agent trong System Prompt / Few-shot:** Khi câu hỏi có lọc theo tháng, quý hoặc năm, **luôn kèm điều kiện lọc trên cột phân vùng `created_ym` (`YYYYMM`)** để kích hoạt Partition Pruning giảm mạnh `bytes scanned` (ví dụ: Quý 3/2025 → `WHERE created_ym BETWEEN 202507 AND 202509`; Năm 2025 → `WHERE created_ym BETWEEN 202501 AND 202512`). Nếu lọc chi tiết theo ngày cụ thể, kết hợp cả hai: `WHERE created_ym = 202509 AND created_at >= TIMESTAMP('2025-09-10') AND created_at < TIMESTAMP('2025-09-20')`.
7. **Tiền tệ & Ngôn ngữ dữ liệu:**
   - Toàn bộ giá trị tiền tệ (`sale_price`, `cost`, `retail_price`) có đơn vị là **USD (`$`)**.
   - Giá trị trong các cột phân loại (`status`, `category`, `department`, `country`, `event_type`) đều bằng **tiếng Anh** → Agent cần ánh xạ thuật ngữ tiếng Việt của người dùng sang đúng giá trị tiếng Anh (ví dụ: *"đơn hoàn trả"* → `status = 'Returned'`, *"thời trang nam"* → `department = 'Men'`, *"áo khoác"* → `category = 'Outerwear & Coats'`).

---

## 6. Mô hình Dữ liệu Hệ thống Ứng dụng (Supabase PostgreSQL + `pgvector`)

Phối hợp cùng **Vũ (`@thmvu`)**, tầng PostgreSQL trên **Supabase** chịu trách nhiệm lưu trữ toàn bộ trạng thái ứng dụng, xác thực RBAC, cổng duyệt **HITL**, nhật ký kiểm toán (`query_audit_logs`) và kho vector cho **LlamaIndex RAG**.

### 6.1. Sơ đồ Thực thể Quan hệ (ERD — Supabase PostgreSQL)

```mermaid
erDiagram
    auth_users ||--|| user_profiles : "mở rộng hồ sơ (id)"
    user_profiles ||--o{ chat_sessions : "sở hữu (user_id)"
    chat_sessions ||--o{ chat_messages : "chứa tin nhắn (session_id)"
    chat_sessions ||--o{ hitl_approvals : "chứa yêu cầu duyệt (session_id)"
    chat_sessions ||--o{ query_audit_logs : "ghi nhật ký (session_id)"
    user_profiles ||--o{ hitl_approvals : "phê duyệt (user_id)"
    user_profiles ||--o{ query_audit_logs : "thực thi (user_id)"
    hitl_approvals ||--o| query_audit_logs : "liên kết (hitl_approval_id)"
    query_audit_logs ||--o| chat_messages : "gắn kết quả (query_log_id)"
    user_profiles ||--o{ schema_metadata : "quản trị (updated_by)"
    user_profiles ||--o{ few_shot_examples : "tạo/duyệt (created_by)"
    user_profiles ||--o{ system_settings : "cấu hình (updated_by)"

    user_profiles {
        UUID id PK
        TEXT email
        TEXT full_name
        TEXT role
        BOOLEAN is_active
        TIMESTAMPTZ created_at
        TIMESTAMPTZ updated_at
    }

    chat_sessions {
        UUID id PK
        UUID user_id FK
        TEXT title
        TEXT status
        TIMESTAMPTZ created_at
        TIMESTAMPTZ updated_at
    }

    chat_messages {
        UUID id PK
        UUID session_id FK
        TEXT role
        TEXT content
        TEXT message_type
        JSONB metadata
        UUID query_log_id FK
        TIMESTAMPTZ created_at
    }

    hitl_approvals {
        UUID id PK
        UUID session_id FK
        TEXT thread_id
        TEXT checkpoint_id
        UUID user_id FK
        TEXT proposed_sql
        TEXT edited_sql
        BIGINT estimated_bytes_scanned
        NUMERIC estimated_cost_usd
        TEXT status
        TEXT decision_note
        TIMESTAMPTZ decided_at
        TIMESTAMPTZ expires_at
        TIMESTAMPTZ created_at
    }

    query_audit_logs {
        UUID id PK
        UUID session_id FK
        UUID user_id FK
        TEXT user_role
        TEXT natural_language_query
        TEXT generated_sql
        TEXT executed_sql
        TEXT status
        TEXT error_message
        INT retry_count
        BIGINT dry_run_bytes_scanned
        BIGINT actual_bytes_billed
        INT execution_time_ms
        INT row_count
        BOOLEAN hitl_required
        UUID hitl_approval_id FK
        SMALLINT feedback_rating
        TEXT feedback_comment
        TIMESTAMPTZ created_at
    }

    schema_metadata {
        UUID id PK
        TEXT table_name
        TEXT column_name
        TEXT data_type
        TEXT business_name_vi
        TEXT description_vi
        JSONB sample_values
        BOOLEAN is_allowed
        VECTOR embedding
        UUID updated_by FK
        TIMESTAMPTZ created_at
        TIMESTAMPTZ updated_at
    }

    few_shot_examples {
        UUID id PK
        TEXT question_vi
        TEXT sql_query
        TEXT_ARRAY tables_used
        TEXT difficulty
        TEXT source
        BOOLEAN is_verified
        VECTOR embedding
        UUID created_by FK
        TIMESTAMPTZ created_at
        TIMESTAMPTZ updated_at
    }

    system_settings {
        TEXT key PK
        JSONB value
        TEXT description
        UUID updated_by FK
        TIMESTAMPTZ updated_at
    }
```

### 6.2. Chi tiết Các Bảng Hệ thống (PostgreSQL / Supabase)

#### 1) `user_profiles` — Hồ sơ Người dùng & Phân quyền RBAC
Liên kết 1–1 với `auth.users` của Supabase Auth.
- `id` (`UUID`, PK, FK → `auth.users(id) ON DELETE CASCADE`)
- `email` (`TEXT`, UNIQUE, NOT NULL)
- `full_name` (`TEXT`)
- `role` (`TEXT`, NOT NULL, `CHECK (role IN ('analyst', 'admin'))`, mặc định `'analyst'`)
- `is_active` (`BOOLEAN`, NOT NULL, mặc định `true`)
- `created_at`, `updated_at` (`TIMESTAMPTZ`, mặc định `now()`)

#### 2) `chat_sessions` — Phiên Hội thoại Đa lượt
Mỗi phiên tương ứng 1 `thread_id` trong LangGraph để duy trì ngữ cảnh hội thoại nhiều lượt.
- `id` (`UUID`, PK, mặc định `gen_random_uuid()`) — dùng trực tiếp làm `thread_id` cho LangGraph Checkpointer.
- `user_id` (`UUID`, NOT NULL, FK → `user_profiles(id)`)
- `title` (`TEXT`, NOT NULL) — tiêu đề tự động rút gọn từ câu hỏi đầu tiên.
- `status` (`TEXT`, `CHECK (status IN ('active', 'archived'))`, mặc định `'active'`)
- `created_at`, `updated_at` (`TIMESTAMPTZ`)

#### 3) `chat_messages` — Lịch sử Tin nhắn trong Phiên
- `id` (`UUID`, PK)
- `session_id` (`UUID`, NOT NULL, FK → `chat_sessions(id) ON DELETE CASCADE`)
- `role` (`TEXT`, `CHECK (role IN ('user', 'assistant', 'system'))`)
- `content` (`TEXT`, NOT NULL) — nội dung câu hỏi tiếng Việt hoặc lời diễn giải/câu hỏi làm rõ của Agent.
- `message_type` (`TEXT`, `CHECK (message_type IN ('text', 'clarification', 'hitl_request', 'query_result', 'error'))`)
- `metadata` (`JSONB`, mặc định `'{}'::jsonb`) — lưu cấu trúc `chart_spec` (Recharts), danh sách cột/dòng kết quả preview, `clarification_options`, hoặc `hitl_approval_id`.
- `query_log_id` (`UUID`, NULLABLE, FK → `query_audit_logs(id)`) — nối trực tiếp tới bản ghi audit và nút đánh giá 👍/👎.
- `created_at` (`TIMESTAMPTZ`)

#### 4) `hitl_approvals` — Trạng thái Duyệt Human-in-the-Loop
Lưu vết các lượt Agent tạm dừng (`interrupt`) chờ người dùng xem trước SQL & dung lượng quét trước khi thực thi.
- `id` (`UUID`, PK)
- `session_id` (`UUID`, NOT NULL, FK → `chat_sessions(id)`)
- `thread_id` (`TEXT`, NOT NULL) — khóa khôi phục trạng thái LangGraph.
- `checkpoint_id` (`TEXT`, NULLABLE) — mã checkpoint chính xác của LangGraph lúc tạm dừng.
- `user_id` (`UUID`, NOT NULL, FK → `user_profiles(id)`)
- `proposed_sql` (`TEXT`, NOT NULL) — câu SQL Agent đề xuất.
- `edited_sql` (`TEXT`, NULLABLE) — câu SQL nếu người dùng chỉnh sửa trước khi duyệt *(phải chạy lại validator & `dry_run` trước khi thực thi)*.
- `estimated_bytes_scanned` (`BIGINT`, NOT NULL) — lấy từ BigQuery `dry_run` (`totalBytesProcessed`).
- `estimated_cost_usd` (`NUMERIC(12, 6)`, NOT NULL) — ước tính theo đơn giá BigQuery On-Demand (\$6.25 / TB).
- `status` (`TEXT`, `CHECK (status IN ('pending', 'approved', 'rejected', 'expired'))`, mặc định `'pending'`)
- `decision_note` (`TEXT`, NULLABLE) — lý do hủy/chỉnh sửa của người dùng.
- `decided_at` (`TIMESTAMPTZ`, NULLABLE)
- `expires_at` (`TIMESTAMPTZ`, NOT NULL) — mặc định hết hạn sau 15 phút nếu không phản hồi.
- `created_at` (`TIMESTAMPTZ`)

#### 5) `query_audit_logs` — Nhật ký Kiểm toán Truy vấn Runtime
Ghi nhận **100% mọi lượt sinh & chạy SQL** để phục vụ trang Admin Logs, tính chi phí và đánh giá phản hồi người dùng.
- `id` (`UUID`, PK)
- `session_id` (`UUID`, NULLABLE, FK → `chat_sessions(id)`)
- `user_id` (`UUID`, NOT NULL, FK → `user_profiles(id)`)
- `user_role` (`TEXT`, NOT NULL) — snapshot vai trò tại thời điểm chạy (`'analyst'` / `'admin'`).
- `natural_language_query` (`TEXT`, NOT NULL) — câu hỏi tiếng Việt gốc.
- `generated_sql` (`TEXT`, NULLABLE) — câu SQL ban đầu do Agent sinh ra.
- `executed_sql` (`TEXT`, NULLABLE) — câu SQL thực tế đã gửi lên BigQuery (sau tự sửa lỗi hoặc HITL edit).
- `status` (`TEXT`, NOT NULL, `CHECK (status IN ('success', 'blocked_safety', 'blocked_cost', 'hitl_rejected', 'execution_error', 'timeout'))`)
- `error_message` (`TEXT`, NULLABLE) — thông báo lỗi từ `sqlglot`, BigQuery hoặc Guardrail.
- `retry_count` (`INT`, NOT NULL, mặc định `0`) — số vòng tự sửa lỗi (Self-Correction, tối đa 3 ở P1).
- `dry_run_bytes_scanned` (`BIGINT`, NULLABLE) — dung lượng quét ước tính trước khi chạy.
- `actual_bytes_billed` (`BIGINT`, NULLABLE) — dung lượng thực tế BigQuery tính phí.
- `execution_time_ms` (`INT`, NULLABLE) — tổng thời gian xử lý (ms).
- `row_count` (`INT`, NULLABLE) — số dòng kết quả trả về.
- `hitl_required` (`BOOLEAN`, NOT NULL, mặc định `false`)
- `hitl_approval_id` (`UUID`, NULLABLE, FK → `hitl_approvals(id)`)
- `feedback_rating` (`SMALLINT`, NULLABLE, `CHECK (feedback_rating IN (-1, 1))`) — `1` = 👍, `-1` = 👎.
- `feedback_comment` (`TEXT`, NULLABLE)
- `created_at` (`TIMESTAMPTZ`, NOT NULL, mặc định `now()`)

#### 6) `schema_metadata` — Từ điển Schema Tiếng Việt & Kho Vector (`pgvector`)
Cho phép `Admin` quản lý bảng/cột được phép truy vấn và cấp ngữ cảnh cho `LlamaIndex` Schema RAG.
- `id` (`UUID`, PK)
- `table_name` (`TEXT`, NOT NULL) — ví dụ `'order_items'`.
- `column_name` (`TEXT`, NULLABLE) — `NULL` nếu là mô tả cấp bảng; tên cột nếu là mô tả cấp cột.
- `data_type` (`TEXT`, NULLABLE) — kiểu dữ liệu BigQuery (`'INT64'`, `'FLOAT64'`, `'STRING'`, `'TIMESTAMP'`).
- `business_name_vi` (`TEXT`, NOT NULL) — tên gọi nghiệp vụ tiếng Việt (ví dụ: *"Giá bán thực tế"*).
- `description_vi` (`TEXT`, NOT NULL) — mô tả chi tiết & hướng dẫn cách dùng/JOIN.
- `sample_values` (`JSONB`, mặc định `'[]'::jsonb`) — danh sách giá trị mẫu (ví dụ `["Complete", "Returned", "Cancelled"]`).
- `is_allowed` (`BOOLEAN`, NOT NULL, mặc định `true`) — Admin có thể tắt cột nhạy cảm (như `users.email`, `users.street_address`) khỏi ngữ cảnh Agent.
- `embedding` (`vector(1536)`) — vector ngữ nghĩa phục vụ tìm kiếm tương đồng (`HNSW` index với cosine distance `<=>`). *(Chiều `1536` tương thích `text-embedding-3-small`; nếu đổi model embedding, cập nhật đồng bộ trong `ADR` của Vũ).*
- `updated_by` (`UUID`, FK → `user_profiles(id)`)
- `created_at`, `updated_at` (`TIMESTAMPTZ`)
- **Unique Constraint:** `UNIQUE (table_name, COALESCE(column_name, '__TABLE__'))`

#### 7) `few_shot_examples` — Kho Ví dụ Mẫu Tiếng Việt → SQL (`pgvector`)
Phục vụ `LlamaIndex` Few-Shot RAG và vòng lặp tự tối ưu từ phản hồi 👍/👎 ở P1.
- `id` (`UUID`, PK)
- `question_vi` (`TEXT`, NOT NULL) — câu hỏi tiếng Việt tự nhiên.
- `sql_query` (`TEXT`, NOT NULL) — câu lệnh BigQuery Standard SQL chuẩn đã kiểm chứng.
- `tables_used` (`TEXT[]`, NOT NULL) — mảng tên bảng liên quan (ví dụ `ARRAY['order_items', 'products']`).
- `difficulty` (`TEXT`, `CHECK (difficulty IN ('easy', 'medium', 'hard'))`, mặc định `'medium'`)
- `source` (`TEXT`, `CHECK (source IN ('curated', 'user_feedback', 'admin'))`, mặc định `'curated'`)
- `is_verified` (`BOOLEAN`, NOT NULL, mặc định `true`) — chỉ các mẫu `is_verified = true` mới được đưa vào RAG.
- `embedding` (`vector(1536)`) — embedding của `question_vi` (`HNSW` index).
- `created_by` (`UUID`, FK → `user_profiles(id)`)
- `created_at`, `updated_at` (`TIMESTAMPTZ`)

#### 8) `system_settings` — Cấu hình Hệ thống Động (Admin)
- `key` (`TEXT`, PK)
- `value` (`JSONB`, NOT NULL)
- `description` (`TEXT`)
- `updated_by` (`UUID`, FK → `user_profiles(id)`)
- `updated_at` (`TIMESTAMPTZ`)
- **Các khóa mặc định đề xuất:**
  - `hitl_threshold_bytes`: `52428800` (50 MB — ngưỡng bật xác nhận HITL)
  - `max_bytes_billed`: `209715200` (200 MB — ngưỡng chặn cứng gửi kèm BigQuery Job)
  - `default_result_limit`: `1000` (số dòng tối đa tự động chèn `LIMIT` nếu SQL thiếu)
  - `max_sql_retries`: `3` (số vòng tự sửa lỗi tối đa ở P1)

> **Lưu ý về LangGraph Checkpointer:** Các bảng nội bộ của `langgraph-checkpoint-postgres` (`checkpoints`, `checkpoint_blobs`, `checkpoint_writes`, `checkpoint_migrations`) sẽ do thư viện LangGraph tự khởi tạo trong cùng database PostgreSQL và ánh xạ với `chat_sessions.id` qua `thread_id`.

---

## 7. Định hướng Lớp `dbt` Semantic Model (P1 — Sprint 3)

Trong giai đoạn P0 (Sprint 1–2), Agent truy vấn trực tiếp trên 7 bảng đã tối ưu Partition/Cluster tại `thelook_ecommerce_dw`. Sang giai đoạn P1 (Sprint 3, phối hợp giữa **Hân** và **Mai**), nhóm sẽ dựng lớp `dbt` Star Schema tại dataset `thelook_marts` để chuẩn hóa sẵn công thức từ `docs/business_glossary.md`:

| Model `dbt` (`thelook_marts`) | Nguồn (`thelook_ecommerce_dw`) | Mục đích chuẩn hóa |
| :--- | :--- | :--- |
| `fct_order_items` | `order_items`, `orders`, `inventory_items` | Gắn sẵn `cost`, `gross_profit`, cờ `is_net_revenue`, `delivery_days` |
| `fct_inventory_status` | `inventory_items`, `products`, `distribution_centers` | Tổng hợp tồn kho sẵn bán (`sold_at IS NULL`) theo SKU & kho phân phối |
| `fct_web_sessions` | `events` | Tổng hợp phiên web, bước phễu cao nhất đạt được (`home → product → cart → purchase`) |
| `dim_users` | `users`, `orders` | Hồ sơ khách hàng kèm nhóm tuổi (`age_group`), ngày mua đầu/cuối |
| `dim_products` | `products`, `distribution_centers` | Danh mục sản phẩm gắn tên kho phân phối |

---

## 8. Checklist Bàn giao sang Các Nhánh Tiếp Theo

- [x] Chốt domain **TheLook E-Commerce** (7 bảng, ~3,2+ triệu dòng) và lý do lựa chọn so với 5 bộ ứng viên khác.
- [x] Đặc tả đầy đủ ERD Mermaid + toàn bộ bảng/cột/kiểu dữ liệu/ý nghĩa tiếng Việt trên **BigQuery** và **Supabase PostgreSQL (`pgvector`)**.
- [x] Cung cấp script [`scripts/bq_setup_thelook.sql`](../scripts/bq_setup_thelook.sql) để tạo dataset Partition/Cluster và chạy kiểm chứng `dry_run`.
- [ ] **Hân (`#2`):** Dựa trên Mục 3 & Mục 5 để hoàn thiện `docs/business_glossary.md`, `docs/user_stories.md`, `docs/user_journey.md`.
- [ ] **Vũ (`#3`, `#5`):** Dựa trên Mục 4 & Mục 6 để khóa `docs/safety_and_hitl.md`, `docs/api_spec.md`, `docs/architecture_diagram.md` và viết migration PostgreSQL + BigQuery Adapter.
- [ ] **Mai (`#4`):** Dựa trên tài liệu này để viết `docs/evaluation_plan.md` (50 câu hỏi TheLook tiếng Việt) và thiết kế `LlamaIndex` RAG.
