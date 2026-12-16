# Đặc tả mô hình dữ liệu và kho phân tích — QueryPilot

- **Mã đề tài:** `DATA-01`
- **Phiên bản:** `1.0`, cập nhật ngày `04-12-2026`
- **Phụ trách:** Vũ Thị Ngọc Mai, tài khoản `@meo225`
- **Issue liên quan:** [QueryPilot-BE #1](https://github.com/thanhpro82/QueryPilot-BE/issues/1)
- **Miền dữ liệu chính thức:** `TheLook E-Commerce` trên nền Google BigQuery tại kho `querypilot-data01.thelook_ecommerce_dw`
- **Phạm vi áp dụng:**
  - **Lê Ngọc Hân, phụ trách phân tích nghiệp vụ và Frontend:** Sử dụng cấu trúc bảng, miền giá trị và quy tắc tính chỉ số tại mục 3 và mục 5 để xây dựng `docs/business_glossary.md`, `docs/user_stories.md`, `docs/user_journey.md` và giao diện quản trị.
  - **Từ Hữu Minh Vũ, phụ trách kiến trúc và Backend:** Sử dụng cấu hình kho BigQuery tại mục 3, mục 4 và lược đồ Supabase PostgreSQL tại mục 6 để đồng bộ `docs/architecture_diagram.md`, `docs/api_spec.md`, `docs/safety_and_hitl.md`, bộ kết nối BigQuery chỉ đọc và cơ chế ghi nhận nhật ký truy vấn.
  - **Vũ Thị Ngọc Mai, phụ trách kiểm thử chất lượng và truy xuất ngữ cảnh:** Sử dụng tài liệu này làm cơ sở cho `docs/evaluation_plan.md`, tầng truy xuất `LlamaIndex` với `pgvector` và lớp mô hình ngữ nghĩa `dbt` ở giai đoạn nâng cao.

---

## 1. Kết quả khảo sát bộ dữ liệu và lý do chọn TheLook E-Commerce

Nhóm đã khảo sát sáu bộ dữ liệu doanh nghiệp trong lĩnh vực bán lẻ và thương mại điện tử để đối chiếu với yêu cầu của đề tài `DATA-01`, bao gồm: có nhiều bảng liên kết khóa ngoại phục vụ truy vấn kết hợp, bao phủ đầy đủ nghiệp vụ bán hàng, tồn kho và vận hành, đồng thời có quy mô hàng triệu bản ghi để kiểm chứng cơ chế ước tính dung lượng quét trên Google BigQuery.

| Bộ dữ liệu ứng viên | Nguồn gốc | Quy mô | Điểm mạnh | Hạn chế đối với đề tài | Kết luận |
| :--- | :--- | :--- | :--- | :--- | :--- |
| Dunnhumby — The Complete Journey | Dữ liệu thực tế | 8 bảng, khoảng 847 MB | Có doanh thu, cửa hàng, nhân khẩu học và chiến dịch khuyến mãi | Cột thời gian lưu dạng số nguyên thay vì ngày chuẩn, thiếu nghiệp vụ tồn kho và giao vận | Loại |
| H&M Personalized Fashion | Dữ liệu thực tế | 4 bảng kèm ảnh, 34,56 GB | Giao dịch thời trang thực tế với hơn 1,3 triệu khách hàng | Ít bảng quan hệ nên độ phức tạp truy vấn kết hợp thấp, không có dữ liệu tồn kho | Loại |
| Corporación Favorita | Dữ liệu thực tế | 8 bảng, khoảng 480 MB | Có thông tin cửa hàng, khu vực địa lý, ngày lễ và hàng trả lại | Chỉ có số lượng bán, thiếu đơn giá nên không tính được doanh thu và lợi nhuận | Loại |
| Instacart Market Basket | Dữ liệu thực tế | 6 bảng, hơn 32 triệu dòng | Quy mô bản ghi lớn, phản ánh rõ chu kỳ mua lặp lại | Không có giá bán, không có khu vực địa lý và không có dữ liệu tồn kho | Loại |
| Contoso Retail DW | Dữ liệu mô phỏng | 6 bảng, từ 1 đến 24 triệu dòng | Tổ chức sẵn theo lược đồ hình sao, có đủ tồn kho và giá vốn | Phải tự sinh tệp dữ liệu và tải thủ công lên hạ tầng đám mây | Dự phòng |
| **TheLook E-Commerce** | **Dữ liệu mô phỏng của Google Looker** | **7 bảng, hơn 3,2 triệu dòng, khoảng 500 MB** | **Lưu trữ sẵn trên Google BigQuery, bao phủ trọn vòng đời từ truy cập web, đặt hàng, giao vận, hoàn trả đến tồn kho, đủ giá bán, giá vốn và dấu thời gian chuẩn** | Dữ liệu mô phỏng, nhưng đổi lại đảm bảo an toàn thông tin cá nhân khi trình diễn công khai | **Lựa chọn chính thức** |

### Bốn lý do chọn TheLook E-Commerce cho đề tài DATA-01

1. **Đáp ứng trọn vẹn nghiệp vụ bán hàng và tồn kho:** Bộ dữ liệu giải quyết trực tiếp các bài toán cốt lõi của sản phẩm như phân tích doanh thu theo kỳ và khu vực, tính lợi nhuận gộp, cảnh báo mặt hàng sắp hết tồn kho tại từng trung tâm phân phối, thống kê tỷ lệ hoàn trả và phân tích phễu chuyển đổi trên trang web.
2. **Độ phức tạp liên kết bảng phù hợp để đánh giá chất lượng sinh SQL:** Cấu trúc bảy bảng có quan hệ khóa ngoại rõ ràng, cho phép thiết kế đầy đủ ba mức độ câu hỏi dễ, trung bình và khó sử dụng truy vấn lồng, biểu thức bảng chung `WITH` và hàm cửa sổ cho bộ 50 câu hỏi đánh giá tự động.
3. **Quy mô đủ lớn để kiểm chứng cơ chế kiểm soát chi phí quét:** Riêng bảng `events` có hơn 2,43 triệu bản ghi và bảng `inventory_items` có khoảng 490.000 bản ghi, tạo ra độ chênh lệch rõ rệt về `totalBytesProcessed` giữa truy vấn có cắt tỉa phân vùng và truy vấn quét toàn bảng khi kiểm thử cổng duyệt HITL cùng hạn mức `maximum_bytes_billed`.
4. **Thuận lợi khi xây dựng lớp mô hình ngữ nghĩa `dbt`:** Dữ liệu nguồn ở dạng chuẩn hóa giao dịch giúp quá trình chuyển đổi sang lược đồ hình sao bằng `dbt` ở Sprint 3 thể hiện rõ giá trị kỹ thuật dữ liệu.

---

## 2. Kiến trúc lưu trữ hai tầng

Hệ thống QueryPilot tách biệt kho dữ liệu phân tích chỉ đọc trên Google BigQuery với cơ sở dữ liệu vận hành ứng dụng trên Supabase PostgreSQL nhằm cách ly tải truy vấn lớn và bảo vệ dữ liệu gốc.

```mermaid
flowchart LR
    subgraph APP["Tầng ứng dụng: Supabase PostgreSQL và pgvector"]
        A1["Xác thực: auth.users"]
        A2["Hội thoại và duyệt: user_profiles, chat_sessions, chat_messages, hitl_approvals"]
        A3["Nhật ký và cấu hình: query_audit_logs, system_settings"]
        A4["Kho vector RAG: schema_metadata, few_shot_examples"]
        A5["Trạng thái LangGraph: bảng checkpoint"]
    end

    subgraph DW["Tầng phân tích chỉ đọc: Google BigQuery"]
        B1["Nguồn công khai: bigquery-public-data.thelook_ecommerce"]
        B2["Kho dự án: querypilot-data01.thelook_ecommerce_dw"]
        B3["Lớp ngữ nghĩa P1: querypilot-data01.thelook_marts"]
        B1 -.->|"Sao chép và phân vùng"| B2
        B2 -.->|"Chuẩn hóa bằng dbt"| B3
    end

    BE["QueryPilot-BE: FastAPI, LangGraph, pgvector RAG"]
    BE <-->|"Đọc và ghi trạng thái"| APP
    BE -->|"Ước tính dry-run và truy vấn SELECT"| B2
    BE -.->|"Truy vấn chỉ số chuẩn hóa"| B3
```

---

## 3. Mô hình dữ liệu kho phân tích trên Google BigQuery

### 3.1. Sơ đồ quan hệ thực thể trên BigQuery

```mermaid
erDiagram
    distribution_centers ||--o{ products : "distribution_center_id"
    distribution_centers ||--o{ inventory_items : "product_distribution_center_id"
    products ||--o{ inventory_items : "product_id"
    products ||--o{ order_items : "product_id"
    inventory_items ||--o| order_items : "inventory_item_id"
    users ||--o{ orders : "user_id"
    users ||--o{ order_items : "user_id"
    users ||--o{ events : "user_id"
    orders ||--|{ order_items : "order_id"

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

### 3.2. Quy mô dữ liệu và chiến lược phân vùng, gom cụm

> **Quyết định thiết kế phân vùng trên môi trường BigQuery Sandbox:** Trong chế độ miễn phí không gắn tài khoản thanh toán của Google BigQuery, các bảng phân vùng theo kiểu `DATE` bị áp thời hạn tự động xóa đối với mọi phân vùng có ngày dữ liệu cũ hơn 60 ngày, dẫn tới mất dữ liệu lịch sử từ năm 2019 đến quý 3 năm 2026. Để bảo toàn trọn vẹn hơn 3,2 triệu bản ghi lịch sử đồng thời giữ nguyên cơ chế cắt tỉa phân vùng khi ước tính `dry_run`, năm bảng lớn được bổ sung cột số nguyên `created_ym` theo định dạng `YYYYMM` và phân vùng bằng `PARTITION BY RANGE_BUCKET(created_ym, GENERATE_ARRAY(201901, 202801, 1))` kết hợp `CLUSTER BY`.

| STT | Tên bảng | Nhóm bảng | Số dòng ước tính | Cấu hình phân vùng | Cấu hình gom cụm | Ghi chú vận hành |
| :-: | :--- | :--- | ---: | :--- | :--- | :--- |
| 1 | `events` | Sự kiện | Khoảng 2.430.000 | `RANGE_BUCKET` trên `created_ym` | `event_type`, `traffic_source`, `user_id` | Bảng lớn nhất khoảng 300 MB, dùng kiểm chứng cổng HITL và trần quét |
| 2 | `inventory_items` | Sự kiện | Khoảng 490.000 | `RANGE_BUCKET` trên `created_ym` | `product_distribution_center_id`, `product_category`, `sold_at` | Mỗi dòng biểu diễn một đơn vị hàng hóa vật lý trong kho |
| 3 | `order_items` | Sự kiện | Khoảng 181.000 | `RANGE_BUCKET` trên `created_ym` | `status`, `product_id`, `user_id` | Bảng nguồn chính để tính doanh thu từ cột `sale_price` |
| 4 | `orders` | Sự kiện | Khoảng 125.000 | `RANGE_BUCKET` trên `created_ym` | `status`, `user_id` | Lưu thông tin chung của đơn hàng, không chứa cột giá tiền |
| 5 | `users` | Chiều | Khoảng 100.000 | `RANGE_BUCKET` trên `created_ym` | `country`, `state`, `traffic_source` | Lưu hồ sơ nhân khẩu học và khu vực địa lý của khách hàng |
| 6 | `products` | Chiều | Khoảng 29.120 | Không phân vùng | `department`, `category`, `brand` | Danh mục mặt hàng thời trang |
| 7 | `distribution_centers` | Chiều | 10 | Không phân vùng | Không gom cụm | Danh sách 10 trung tâm phân phối tại Hoa Kỳ |

---

### 3.3. Đặc tả chi tiết từng bảng và cột trên BigQuery

#### 1. Bảng `orders` — Đơn hàng
- **Đơn vị bản ghi:** Mỗi dòng tương ứng với một đơn đặt hàng của khách hàng.

| Tên cột | Kiểu dữ liệu | Ràng buộc khóa | Ý nghĩa nghiệp vụ | Giá trị mẫu và ghi chú |
| :--- | :--- | :--- | :--- | :--- |
| `order_id` | `INT64` | PK, NOT NULL | Mã định danh duy nhất của đơn hàng | Số nguyên dương tăng dần |
| `user_id` | `INT64` | FK tới `users.id` | Mã khách hàng đặt đơn | Liên kết sang bảng `users` |
| `status` | `STRING` | NOT NULL | Trạng thái xử lý đơn hàng | `'Complete'`, `'Processing'`, `'Shipped'`, `'Cancelled'`, `'Returned'` |
| `gender` | `STRING` | NULLABLE | Giới tính người đặt hàng | `'M'` là nam, `'F'` là nữ |
| `created_at` | `TIMESTAMP` | NOT NULL | Thời điểm khởi tạo đơn hàng theo giờ UTC | Ví dụ `2025-08-15 10:23:00 UTC` |
| `created_ym` | `INT64` | NOT NULL | Tháng tạo đơn dạng `YYYYMM`, dùng làm khóa phân vùng | Ví dụ `202508`, dùng để lọc cắt tỉa phân vùng |
| `returned_at` | `TIMESTAMP` | NULLABLE | Thời điểm khách hoàn trả đơn hàng | Nhận giá trị `NULL` nếu đơn không hoàn trả |
| `shipped_at` | `TIMESTAMP` | NULLABLE | Thời điểm xuất kho bàn giao vận chuyển | Nhận giá trị `NULL` nếu đơn chưa giao hoặc đã hủy |
| `delivered_at` | `TIMESTAMP` | NULLABLE | Thời điểm giao hàng thành công cho khách | Chỉ có giá trị khi đơn đã giao tới khách |
| `num_of_item` | `INT64` | NOT NULL | Tổng số lượng sản phẩm trong đơn hàng | Thường từ `1` đến `4` |

#### 2. Bảng `order_items` — Chi tiết đơn hàng
- **Đơn vị bản ghi:** Mỗi dòng tương ứng với một đơn vị sản phẩm cụ thể nằm trong đơn hàng. Đây là bảng nguồn bắt buộc khi tính doanh thu.

| Tên cột | Kiểu dữ liệu | Ràng buộc khóa | Ý nghĩa nghiệp vụ | Giá trị mẫu và ghi chú |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `INT64` | PK, NOT NULL | Mã định danh dòng chi tiết đơn hàng | Số nguyên duy nhất |
| `order_id` | `INT64` | FK tới `orders.order_id` | Mã đơn hàng gốc chứa mặt hàng này | Dùng khi gom nhóm theo đơn hàng |
| `user_id` | `INT64` | FK tới `users.id` | Mã khách hàng mua sản phẩm | Đồng nhất với `orders.user_id` |
| `product_id` | `INT64` | FK tới `products.id` | Mã danh mục sản phẩm | Dùng liên kết sang bảng `products` |
| `inventory_item_id` | `INT64` | FK tới `inventory_items.id` | Mã đơn vị hàng tồn kho vật lý đã xuất bán | Quan hệ một đối một với đơn vị hàng đã bán |
| `status` | `STRING` | NOT NULL | Trạng thái của từng dòng sản phẩm | `'Complete'`, `'Processing'`, `'Shipped'`, `'Cancelled'`, `'Returned'` |
| `created_at` | `TIMESTAMP` | NOT NULL | Thời điểm ghi nhận dòng chi tiết đơn hàng theo UTC | Dùng khi lọc chi tiết tới cấp ngày hoặc giờ |
| `created_ym` | `INT64` | NOT NULL | Tháng phát sinh dạng `YYYYMM`, dùng làm khóa phân vùng | Ví dụ quý 3 năm 2025 lọc từ `202507` đến `202509` |
| `shipped_at` | `TIMESTAMP` | NULLABLE | Thời điểm xuất kho giao vận | `NULL` nếu chưa xuất kho |
| `delivered_at` | `TIMESTAMP` | NULLABLE | Thời điểm giao hàng thành công | Dùng tính thời gian giao hàng thực tế |
| `returned_at` | `TIMESTAMP` | NULLABLE | Thời điểm hoàn trả mặt hàng | Có giá trị khi `status = 'Returned'` |
| `sale_price` | `FLOAT64` | NOT NULL | Giá bán thực tế của mặt hàng tính bằng USD | Cột chuẩn duy nhất để tính doanh thu bán hàng |

#### 3. Bảng `inventory_items` — Hàng tồn kho vật lý
- **Đơn vị bản ghi:** Mỗi dòng tương ứng với một đơn vị sản phẩm vật lý được nhập vào trung tâm phân phối.

| Tên cột | Kiểu dữ liệu | Ràng buộc khóa | Ý nghĩa nghiệp vụ | Giá trị mẫu và ghi chú |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `INT64` | PK, NOT NULL | Mã định danh đơn vị tồn kho vật lý | Số nguyên duy nhất |
| `product_id` | `INT64` | FK tới `products.id` | Mã danh mục sản phẩm tương ứng | Liên kết sang `products` |
| `created_at` | `TIMESTAMP` | NOT NULL | Thời điểm nhập đơn vị hàng vào kho theo UTC | Dùng tính tuổi lưu kho của hàng hóa |
| `created_ym` | `INT64` | NOT NULL | Tháng nhập kho dạng `YYYYMM`, dùng làm khóa phân vùng | Ví dụ `202509` |
| `sold_at` | `TIMESTAMP` | NULLABLE | Thời điểm đơn vị hàng được bán ra khỏi kho | Giá trị `IS NULL` biểu thị hàng vẫn đang tồn trong kho |
| `cost` | `FLOAT64` | NOT NULL | Giá vốn nhập kho của đơn vị hàng tính bằng USD | Dùng để tính giá vốn hàng bán và lợi nhuận gộp |
| `product_category` | `STRING` | NULLABLE | Danh mục sản phẩm lưu dư thừa để tăng tốc truy vấn | `'Jeans'`, `'Tops & Tees'`, `'Sweaters'` |
| `product_name` | `STRING` | NULLABLE | Tên sản phẩm lưu dư thừa | Cho phép thống kê tồn kho nhanh không cần nối bảng |
| `product_brand` | `STRING` | NULLABLE | Thương hiệu sản phẩm lưu dư thừa | `'Calvin Klein'`, `'Carhartt'`, `'Levi''s'` |
| `product_retail_price` | `FLOAT64` | NULLABLE | Giá bán lẻ niêm yết lưu dư thừa tính bằng USD | Giá niêm yết gốc của sản phẩm |
| `product_department` | `STRING` | NULLABLE | Ngành hàng theo giới tính lưu dư thừa | `'Men'`, `'Women'` |
| `product_sku` | `STRING` | NULLABLE | Mã quản lý sản phẩm lưu dư thừa | Chuỗi định danh 32 ký tự |
| `product_distribution_center_id` | `INT64` | FK tới `distribution_centers.id` | Mã trung tâm phân phối đang lưu giữ mặt hàng | Nhận giá trị từ `1` đến `10` |

#### 4. Bảng `products` — Danh mục sản phẩm
- **Đơn vị bản ghi:** Mỗi dòng tương ứng với một mã sản phẩm trong danh mục kinh doanh.

| Tên cột | Kiểu dữ liệu | Ràng buộc khóa | Ý nghĩa nghiệp vụ | Giá trị mẫu và ghi chú |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `INT64` | PK, NOT NULL | Mã định danh sản phẩm | Từ `1` đến `29120` |
| `cost` | `FLOAT64` | NOT NULL | Giá vốn tiêu chuẩn của sản phẩm tính bằng USD | Số thực dương |
| `category` | `STRING` | NOT NULL | Nhóm danh mục mặt hàng gồm 26 phân loại | `'Intimates'`, `'Jeans'`, `'Tops & Tees'`, `'Outerwear & Coats'`, `'Dresses'`, `'Active'` |
| `name` | `STRING` | NULLABLE | Tên thương mại đầy đủ của sản phẩm | Chuỗi mô tả sản phẩm |
| `brand` | `STRING` | NULLABLE | Thương hiệu thời trang | Gồm hơn 2.700 thương hiệu |
| `retail_price` | `FLOAT64` | NOT NULL | Giá bán lẻ niêm yết tính bằng USD | Không dùng trực tiếp thay cho `sale_price` khi tính doanh thu thực |
| `department` | `STRING` | NOT NULL | Ngành hàng chính theo đối tượng khách hàng | `'Men'`, `'Women'` |
| `sku` | `STRING` | NOT NULL | Mã định danh quản lý hàng hóa SKU | Chuỗi ký tự duy nhất theo mặt hàng |
| `distribution_center_id` | `INT64` | FK tới `distribution_centers.id` | Mã kho phân phối phụ trách chính của sản phẩm | Nhận giá trị từ `1` đến `10` |

#### 5. Bảng `distribution_centers` — Trung tâm phân phối
- **Đơn vị bản ghi:** Mỗi dòng tương ứng với một trung tâm kho vận tại Hoa Kỳ.

| Tên cột | Kiểu dữ liệu | Ràng buộc khóa | Ý nghĩa nghiệp vụ | Giá trị mẫu và ghi chú |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `INT64` | PK, NOT NULL | Mã định danh trung tâm phân phối | Từ `1` đến `10` |
| `name` | `STRING` | NOT NULL | Tên trung tâm phân phối kèm bang đặt kho | `'Memphis TN'`, `'Chicago IL'`, `'Houston TX'`, `'Los Angeles CA'`, `'New Orleans LA'`, `'Port Authority of New York/New Jersey NY/NJ'`, `'Philadelphia PA'`, `'Mobile AL'`, `'Charleston SC'`, `'Savannah GA'` |
| `latitude` | `FLOAT64` | NOT NULL | Vĩ độ địa lý của kho hàng | Tọa độ thực tế |
| `longitude` | `FLOAT64` | NOT NULL | Kinh độ địa lý của kho hàng | Khi truyền vào hàm `ST_GEOGPOINT` cần đặt kinh độ trước vĩ độ |

#### 6. Bảng `users` — Hồ sơ khách hàng
- **Đơn vị bản ghi:** Mỗi dòng tương ứng với một tài khoản khách hàng đã đăng ký trên hệ thống.

| Tên cột | Kiểu dữ liệu | Ràng buộc khóa | Ý nghĩa nghiệp vụ | Giá trị mẫu và ghi chú |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `INT64` | PK, NOT NULL | Mã định danh khách hàng | Từ `1` đến `100000` |
| `first_name` | `STRING` | NULLABLE | Tên gọi của khách hàng | Thuộc nhóm thông tin định danh cá nhân cần hạn chế truy vấn trực tiếp |
| `last_name` | `STRING` | NULLABLE | Họ của khách hàng | Thuộc nhóm thông tin định danh cá nhân cần hạn chế truy vấn trực tiếp |
| `email` | `STRING` | NULLABLE | Địa chỉ thư điện tử | Chặn truy xuất trong luồng hỏi đáp thông thường theo chính sách an toàn |
| `age` | `INT64` | NULLABLE | Độ tuổi của khách hàng | Phổ biến từ `12` đến `70` |
| `gender` | `STRING` | NULLABLE | Giới tính khách hàng | `'M'`, `'F'` |
| `state` | `STRING` | NULLABLE | Bang hoặc tỉnh thành cư trú | `'California'`, `'Texas'`, `'Guangdong'` |
| `street_address` | `STRING` | NULLABLE | Địa chỉ chi tiết nơi ở | Chặn truy xuất trực tiếp để bảo vệ dữ liệu cá nhân |
| `postal_code` | `STRING` | NULLABLE | Mã bưu chính khu vực | Chuỗi ký tự mã vùng |
| `city` | `STRING` | NULLABLE | Thành phố cư trú | Tên thành phố tiếng Anh |
| `country` | `STRING` | NULLABLE | Quốc gia cư trú | `'China'`, `'United States'`, `'Brasil'`, `'South Korea'`, `'France'`, `'United Kingdom'`, `'Germany'`, `'Spain'`, `'Japan'` |
| `latitude` | `FLOAT64` | NULLABLE | Vĩ độ khu vực khách hàng | Tọa độ địa lý |
| `longitude` | `FLOAT64` | NULLABLE | Kinh độ khu vực khách hàng | Tọa độ địa lý |
| `traffic_source` | `STRING` | NULLABLE | Kênh tiếp thị thu hút khách đăng ký ban đầu | `'Search'`, `'Organic'`, `'Facebook'`, `'Email'`, `'Display'` |
| `created_at` | `TIMESTAMP` | NOT NULL | Thời điểm tạo tài khoản theo UTC | Dùng phân tích tăng trưởng khách hàng mới |
| `created_ym` | `INT64` | NOT NULL | Tháng đăng ký dạng `YYYYMM`, dùng làm khóa phân vùng | Ví dụ `202509` |

#### 7. Bảng `events` — Nhật ký hành vi người dùng trên web
- **Đơn vị bản ghi:** Mỗi dòng tương ứng với một thao tác xem trang hoặc tương tác trong phiên truy cập web.

| Tên cột | Kiểu dữ liệu | Ràng buộc khóa | Ý nghĩa nghiệp vụ | Giá trị mẫu và ghi chú |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `INT64` | PK, NOT NULL | Mã định danh sự kiện | Số nguyên duy nhất |
| `user_id` | `INT64` | FK tới `users.id`, NULLABLE | Mã khách hàng thực hiện thao tác | Nhận giá trị `NULL` đối với khách vãng lai chưa đăng nhập |
| `sequence_number` | `INT64` | NOT NULL | Thứ tự bước thao tác trong cùng một phiên truy cập | Bắt đầu từ `1` tăng dần |
| `session_id` | `STRING` | NOT NULL | Mã định danh phiên làm việc trên trình duyệt | Dùng `COUNT(DISTINCT session_id)` khi tính số phiên truy cập |
| `created_at` | `TIMESTAMP` | NOT NULL | Thời điểm phát sinh sự kiện theo UTC | Dấu thời gian chi tiết của hành vi |
| `created_ym` | `INT64` | NOT NULL | Tháng phát sinh dạng `YYYYMM`, dùng làm khóa phân vùng | Khuyến nghị luôn lọc theo cột này để giảm dung lượng quét |
| `ip_address` | `STRING` | NULLABLE | Địa chỉ mạng của thiết bị truy cập | Chặn truy xuất trực tiếp theo quy tắc bảo mật thông tin |
| `city` | `STRING` | NULLABLE | Thành phố ghi nhận từ kết nối truy cập | Tên thành phố |
| `state` | `STRING` | NULLABLE | Bang hoặc tỉnh thành ghi nhận khi truy cập | Tên bang hoặc tỉnh |
| `postal_code` | `STRING` | NULLABLE | Mã bưu chính ghi nhận khi truy cập | Mã vùng |
| `browser` | `STRING` | NULLABLE | Trình duyệt người dùng sử dụng | `'Chrome'`, `'Safari'`, `'Firefox'`, `'IE'`, `'Other'` |
| `traffic_source` | `STRING` | NULLABLE | Nguồn dẫn lưu lượng của phiên truy cập | `'Adwords'`, `'Email'`, `'Facebook'`, `'Organic'`, `'YouTube'` |
| `uri` | `STRING` | NULLABLE | Đường dẫn trang được mở | Ví dụ `'/product/123'`, `'/cart'`, `'/purchase'` |
| `event_type` | `STRING` | NOT NULL | Loại sự kiện trong phễu mua sắm | `'home'`, `'department'`, `'product'`, `'cart'`, `'purchase'`, `'cancel'` |

---

## 4. Thiết lập BigQuery, kiểm chứng dry-run và ngưỡng kiểm soát chi phí

### 4.1. Khởi tạo dữ liệu và phân quyền truy cập chỉ đọc

- **Tệp kịch bản SQL khởi tạo:** [scripts/bq_setup_thelook.sql](../scripts/bq_setup_thelook.sql)
- **Nguồn dữ liệu gốc:** `bigquery-public-data.thelook_ecommerce`
- **Kho dữ liệu đích của dự án:** `querypilot-data01.thelook_ecommerce_dw` đặt tại vùng lưu trữ `US`
- **Tài khoản dịch vụ dành cho Backend:** Được cấu hình theo nguyên tắc tối thiểu hóa quyền hạn với đúng hai vai trò trên Google Cloud IAM:
  - `roles/bigquery.dataViewer` cho phép đọc siêu dữ liệu và nội dung bảng nhưng chặn hoàn toàn thao tác thêm, sửa, xóa hoặc thay đổi cấu trúc bảng.
  - `roles/bigquery.jobUser` trên dự án `querypilot-data01` cho phép khởi tạo tác vụ ước tính `dry_run` và thực thi truy vấn `SELECT`.

### 4.2. Kết quả thực nghiệm kiểm chứng dung lượng quét trên querypilot-data01

Ba mẫu đo chi phí trong [scripts/bq_setup_thelook.sql](../scripts/bq_setup_thelook.sql) đã được kiểm chứng trực tiếp trên kho `querypilot-data01.thelook_ecommerce_dw` để xác thực sự chênh lệch về `totalBytesProcessed` ứng với ba mức kiểm soát chi phí của hệ thống:

| Kịch bản kiểm chứng | Nội dung truy vấn | Phạm vi đọc dữ liệu | Kết quả đo `dry_run` thực tế | Hành vi xử lý của hệ thống |
| :--- | :--- | :--- | ---: | :--- |
| Kịch bản A — Truy vấn nhẹ có cắt tỉa phân vùng | Tính doanh thu thuần và số đơn theo danh mục trong quý 3 năm 2025 với điều kiện `oi.created_ym BETWEEN 202507 AND 202509` | Chỉ đọc đúng 3 phân vùng tháng của bảng `order_items` kết hợp bảng `products` | `1.002,13 KB` | Thực thi tự động không cần chờ duyệt |
| Kịch bản B — Truy vấn trung bình trên bảng lớn | Thống kê phễu hành vi theo nguồn truy cập và loại sự kiện trên toàn bộ thời gian của bảng `events` gồm 4 cột | Đọc toàn bộ hơn 2,43 triệu dòng trên 4 cột cần thiết của bảng `events` | `145,52 MB` | Tạm dừng luồng để hiển thị câu SQL kèm dung lượng ước tính và chờ người dùng xác nhận HITL |
| Kịch bản C — Vượt trần quét | Thống kê tổng hợp sự kiện theo nguồn, loại, trình duyệt và khu vực | Quét toàn bộ phân vùng events, kết quả không chứa định danh phiên hoặc cột PII | `245.414.620 byte` (khoảng `234,05 MiB`, đo 05/12/2026) | `COST_LIMIT` sau dry-run khi truy vấn được quyền theo allowlist P0 |
| Kịch bản D — Vượt quyền | Yêu cầu đọc IP trên bảng events | Chặn tại lớp quyền trước khi gọi BigQuery | — | `ACCESS_DENIED` |

Kịch bản C đo trực tiếp bằng BigQuery dry-run. Tập truy vấn của adapter #5 còn giới hạn ở một số bảng, nên ca này là tiêu chí tích hợp P0 khi allowlist hỗ trợ truy vấn tổng hợp trên events. Số byte phụ thuộc snapshot dữ liệu.

Script setup chỉ tạo bảng chưa tồn tại. Khi cần đổi kiểu phân vùng hoặc nạp lại bảng có sẵn, dùng migration riêng với bảng staging, xác minh schema và số dòng trước khi chuyển sang bảng mới. Các ví dụ dry-run nằm trong khối comment để chạy setup không vô tình thực thi chúng.

> **Ngưỡng kiểm soát dung lượng quét thống nhất với tài liệu an toàn của Backend:**
> - Dưới `50 MiB`, tức từ `0` đến `52.428.799` byte: Cho phép chạy tự động.
> - Từ `50 MiB` đến `200 MiB`, tức từ `52.428.800` đến `209.715.200` byte: Bắt buộc kích hoạt bước xác nhận HITL từ người dùng trước khi gửi tác vụ thực thi.
> - Trên `200 MiB`, tức từ `209.715.201` byte trở lên: Chặn cứng và đặt tham số `maximum_bytes_billed = 209715200` trên mọi tác vụ gửi tới BigQuery.

---

## 5. Quy tắc tính chỉ số nghiệp vụ và lưu ý xử lý dữ liệu

Các quy tắc dưới đây là cơ sở bắt buộc để chuẩn hóa `docs/business_glossary.md` và xây dựng tập chỉ dẫn cho AI Agent nhằm tránh sai lệch số liệu khi sinh câu lệnh SQL:

1. **Quy tắc tính doanh thu bán hàng:**
   - Bảng `orders` không có cột giá trị tiền tệ và cột `products.retail_price` chỉ phản ánh giá niêm yết, không phản ánh giá giao dịch thực tế.
   - Mọi chỉ số doanh thu bắt buộc tính từ cột `order_items.sale_price`.
   - Cần phân biệt rõ tổng giá trị đặt hàng gộp GMV tính bằng `SUM(order_items.sale_price)` trên toàn bộ đơn với doanh thu thuần tính bằng `SUM(order_items.sale_price)` sau khi loại bỏ các dòng có `status IN ('Cancelled', 'Returned')`. Nếu câu hỏi người dùng chỉ nói doanh thu chung, ưu tiên áp dụng công thức doanh thu thuần theo quy ước thống nhất trong từ điển nghiệp vụ.

2. **Quy tắc tính giá vốn và lợi nhuận gộp:**
   - Giá vốn thực tế của từng sản phẩm xuất bán được lấy qua liên kết `order_items.inventory_item_id = inventory_items.id` tại cột `inventory_items.cost`.
   - Lợi nhuận gộp tính bằng `SUM(order_items.sale_price - inventory_items.cost)` trên tập đơn hàng hợp lệ.
   - Tỷ suất lợi nhuận gộp tính bằng `SAFE_DIVIDE(SUM(order_items.sale_price - inventory_items.cost), SUM(order_items.sale_price)) * 100`, luôn dùng hàm `SAFE_DIVIDE` của BigQuery để tránh lỗi chia cho số không.

3. **Quy tắc xác định lượng hàng tồn kho hiện tại:**
   - Trong bảng `inventory_items`, các bản ghi có `sold_at IS NULL` đại diện cho lượng hàng vật lý đang còn nằm trong kho sẵn sàng để bán.
   - Số lượng tồn kho hiện hành theo mặt hàng hoặc theo trung tâm phân phối được tính bằng `COUNTIF(sold_at IS NULL)` trên toàn bộ dòng, nhóm theo `product_id` và `product_distribution_center_id`. Không lọc `sold_at IS NULL` trước khi nhóm vì sẽ làm mất các cặp đã về 0, khớp M15 và M16 của `business_glossary.md`.

4. **Tránh nhân bản bản ghi khi kết hợp bảng đơn hàng và chi tiết đơn hàng:**
   - Một dòng trong `orders` liên kết với nhiều dòng trong `order_items`. Khi nối hai bảng này, tuyệt đối không dùng `SUM(orders.num_of_item)` vì giá trị sẽ bị cộng lặp theo số dòng chi tiết. Thay vào đó phải dùng `COUNT(order_items.id)` để đếm tổng số đơn vị sản phẩm và `COUNT(DISTINCT orders.order_id)` để đếm tổng số đơn hàng.

5. **Xử lý giá trị rỗng trong nhật ký sự kiện web:**
   - Cột `events.user_id` nhận giá trị `NULL` đối với lượt truy cập chưa đăng nhập. Khi thống kê lưu lượng truy cập hoặc tính tỷ lệ chuyển đổi theo phiên, cần đếm trên `COUNT(DISTINCT session_id)` thay vì đếm trên `user_id`.

6. **Quy tắc lọc thời gian để kích hoạt cắt tỉa phân vùng:**
   - Khi người dùng đặt câu hỏi giới hạn theo tháng, quý hoặc năm, câu lệnh SQL sinh ra cần kèm điều kiện lọc trực tiếp trên cột phân vùng `created_ym` theo dạng `YYYYMM`, ví dụ quý 3 năm 2025 viết là `WHERE created_ym BETWEEN 202507 AND 202509`.
   - Nếu người dùng lọc theo khoảng ngày cụ thể, kết hợp đồng thời điều kiện trên `created_ym` và biểu thức so sánh trên `created_at` để vừa cắt tỉa phân vùng vừa đảm bảo độ chính xác tới từng thời điểm.

7. **Đơn vị tiền tệ và ánh xạ ngôn ngữ giá trị:**
   - Toàn bộ giá trị tiền tệ trong kho dữ liệu đều tính theo đơn vị đô la Mỹ `USD`.
   - Toàn bộ giá trị phân loại trong dữ liệu gốc như trạng thái đơn hàng, ngành hàng, danh mục sản phẩm, quốc gia và loại sự kiện đều lưu bằng tiếng Anh. Tầng truy xuất ngữ cảnh cần cung cấp danh sách giá trị mẫu để AI Agent ánh xạ chính xác từ câu hỏi tiếng Việt sang giá trị tiếng Anh tương ứng trong mệnh đề `WHERE`.

---

## 6. Mô hình dữ liệu hệ thống ứng dụng trên Supabase PostgreSQL

Tầng cơ sở dữ liệu ứng dụng trên Supabase PostgreSQL kết hợp tiện ích mở rộng `pgvector` đảm nhận quản lý hồ sơ phân quyền, lịch sử hội thoại đa lượt, trạng thái chờ phê duyệt HITL, nhật ký kiểm toán truy vấn và kho vector phục vụ truy xuất ngữ cảnh.

### 6.1. Sơ đồ quan hệ thực thể trên Supabase PostgreSQL

```mermaid
erDiagram
    auth_users ||--|| user_profiles : "id"
    user_profiles ||--o{ chat_sessions : "user_id"
    chat_sessions ||--o{ chat_messages : "session_id"
    chat_sessions ||--o{ hitl_approvals : "session_id"
    chat_sessions ||--o{ query_audit_logs : "session_id"
    user_profiles ||--o{ hitl_approvals : "user_id"
    user_profiles ||--o{ query_audit_logs : "user_id"
    hitl_approvals ||--o| query_audit_logs : "hitl_approval_id"
    query_audit_logs ||--o| chat_messages : "query_log_id"
    user_profiles ||--o{ schema_metadata : "updated_by"
    user_profiles ||--o{ few_shot_examples : "created_by"
    user_profiles ||--o{ system_settings : "updated_by"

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
        INT sql_version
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
        TEXT query_id
        UUID session_id FK
        UUID user_id FK
        TEXT user_role
        TEXT natural_language_query
        TEXT generated_sql
        TEXT executed_sql
        INT sql_version
        TEXT status
        TEXT error_code
        TEXT error_message
        INT retry_count
        BIGINT dry_run_bytes_scanned
        BIGINT actual_bytes_billed
        TEXT job_id
        INT execution_time_ms
        INT row_count
        BOOLEAN hitl_required
        UUID hitl_approval_id FK
        UUID approved_by FK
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
        UUID origin_query_id UK
        TEXT original_question
        TEXT question_vi
        TEXT sql_query
        TEXT sql_hash UK
        TEXT status
        JSONB sample_rows
        JSONB similar_example
        BOOLEAN feedback_withdrawn
        UUID approved_by
        UUID reviewed_by
        TEXT_ARRAY tables_used
        TEXT difficulty
        TEXT source
        BOOLEAN is_verified
        VECTOR embedding
        UUID created_by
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

### 6.2. Đặc tả chi tiết các bảng hệ thống

#### 1. Bảng `user_profiles` — Hồ sơ người dùng và phân quyền
Mở rộng trực tiếp từ bảng `auth.users` của Supabase Auth theo quan hệ một đối một:
- `id`: Kiểu `UUID`, khóa chính, tham chiếu `auth.users(id) ON DELETE CASCADE`.
- `email`: Kiểu `TEXT`, duy nhất, không để trống.
- `full_name`: Kiểu `TEXT`, họ và tên hiển thị.
- `role`: Kiểu `TEXT`, bắt buộc thuộc tập giá trị `'analyst'` hoặc `'admin'`, mặc định là `'analyst'`.
- `is_active`: Kiểu `BOOLEAN`, trạng thái kích hoạt tài khoản, mặc định là `true`.
- `created_at`, `updated_at`: Kiểu `TIMESTAMPTZ`, mặc định `now()`.

#### 2. Bảng `chat_sessions` — Phiên hội thoại nhiều lượt
Mỗi phiên hội thoại ánh xạ với một định danh luồng xử lý của LangGraph để duy trì ngữ cảnh xuyên suốt các câu hỏi nối tiếp:
- `id`: Kiểu `UUID`, khóa chính, đồng thời đóng vai trò là `thread_id` trong bộ lưu trạng thái của LangGraph.
- `user_id`: Kiểu `UUID`, khóa ngoại tham chiếu `user_profiles(id)`.
- `title`: Kiểu `TEXT`, tiêu đề tóm tắt phiên hội thoại sinh từ câu hỏi mở đầu.
- `status`: Kiểu `TEXT`, nhận giá trị `'active'` hoặc `'archived'`, mặc định là `'active'`.
- `created_at`, `updated_at`: Kiểu `TIMESTAMPTZ`.

#### 3. Bảng `chat_messages` — Lịch sử tin nhắn trong phiên
- `id`: Kiểu `UUID`, khóa chính.
- `session_id`: Kiểu `UUID`, khóa ngoại tham chiếu `chat_sessions(id) ON DELETE CASCADE`.
- `role`: Kiểu `TEXT`, nhận giá trị `'user'`, `'assistant'` hoặc `'system'`.
- `content`: Kiểu `TEXT`, lưu câu hỏi tiếng Việt của người dùng, câu hỏi làm rõ hoặc lời diễn giải kết quả của trợ lý AI.
- `message_type`: Kiểu `TEXT`, nhận giá trị `'text'`, `'clarification'`, `'hitl_request'`, `'query_result'` hoặc `'error'`.
- `metadata`: Kiểu `JSONB`, lưu cấu hình biểu đồ `chart_spec` cho Recharts, dữ liệu bảng tóm tắt hoặc tham chiếu trạng thái phiên.
- `query_log_id`: Kiểu `UUID`, có thể để trống, tham chiếu `query_audit_logs(id)` để gắn kết quả hiển thị với bản ghi kiểm toán và đánh giá chất lượng.
- `created_at`: Kiểu `TIMESTAMPTZ`.

#### 4. Bảng `hitl_approvals` — Quản lý trạng thái phê duyệt truy vấn lớn
Ghi nhận các lượt luồng tác tử tạm dừng để chờ người dùng xem xét câu lệnh SQL và dung lượng quét dự kiến:
- `id`: Kiểu `UUID`, khóa chính.
- `session_id`: Kiểu `UUID`, khóa ngoại tham chiếu `chat_sessions(id)`.
- `thread_id`: Kiểu `TEXT`, định danh luồng dùng để khôi phục tiến trình LangGraph.
- `checkpoint_id`: Kiểu `TEXT`, mã điểm dừng trạng thái tại thời điểm chờ duyệt.
- `user_id`: Kiểu `UUID`, người sở hữu phiên truy vấn.
- `proposed_sql`: Kiểu `TEXT`, câu lệnh SQL do AI sinh ra.
- `edited_sql`: Kiểu `TEXT`, có thể để trống, lưu câu lệnh SQL do người dùng chỉnh sửa lại. Mọi câu lệnh đã chỉnh sửa bắt buộc đi qua bộ kiểm tra cú pháp và ước tính `dry_run` mới trước khi thực thi.
- `sql_version`: Kiểu `INT`, số thứ tự phiên bản câu lệnh SQL trong lượt truy vấn, bắt đầu từ `1`.
- `estimated_bytes_scanned`: Kiểu `BIGINT`, dung lượng quét dự kiến thu được từ BigQuery `dry_run`.
- `estimated_cost_usd`: Kiểu `NUMERIC(12, 6)`, chi phí ước tính quy đổi theo biểu giá truy vấn của BigQuery.
- `status`: Kiểu `TEXT`, nhận giá trị `'pending'`, `'approved'`, `'rejected'` hoặc `'expired'`, mặc định là `'pending'`.
- `decision_note`: Kiểu `TEXT`, ghi chú lý do từ chối hoặc điều chỉnh nếu có.
- `decided_at`: Kiểu `TIMESTAMPTZ`, thời điểm người dùng đưa ra quyết định.
- `expires_at`: Kiểu `TIMESTAMPTZ`, thời điểm hết hạn hiệu lực chờ duyệt, mặc định sau 15 phút.
- `created_at`: Kiểu `TIMESTAMPTZ`.

#### 5. Bảng `query_audit_logs` — Nhật ký kiểm toán truy vấn vận hành
Ghi nhận toàn bộ các lượt sinh câu lệnh, kiểm tra an toàn, từ chối vượt trần và thực thi trên kho dữ liệu để phục vụ giám sát vận hành của quản trị viên. Trong trường hợp tầng Backend tách thêm bảng sự kiện chi tiết `query_audit_events` theo từng bước chuyển trạng thái, hai bảng liên kết với nhau qua mã định danh `query_id`:
- `id`: Kiểu `UUID`, khóa chính.
- `query_id`: Kiểu `TEXT`, mã định danh duy nhất của lượt truy vấn trên tầng giao tiếp API.
- `session_id`: Kiểu `UUID`, khóa ngoại tham chiếu `chat_sessions(id)`.
- `user_id`: Kiểu `UUID`, khóa ngoại tham chiếu `user_profiles(id)`.
- `user_role`: Kiểu `TEXT`, vai trò người dùng tại thời điểm phát sinh truy vấn.
- `natural_language_query`: Kiểu `TEXT`, nội dung câu hỏi tiếng Việt đã loại bỏ dữ liệu nhạy cảm nếu có.
- `generated_sql`: Kiểu `TEXT`, câu lệnh SQL ban đầu do mô hình ngôn ngữ sinh ra.
- `executed_sql`: Kiểu `TEXT`, câu lệnh SQL thực tế gửi tới BigQuery sau khi qua kiểm duyệt hoặc tự sửa lỗi.
- `sql_version`: Kiểu `INT`, phiên bản câu lệnh SQL được áp dụng.
- `status`: Kiểu `TEXT`, nhận giá trị `'success'`, `'blocked_safety'`, `'blocked_cost'`, `'hitl_rejected'`, `'execution_error'` hoặc `'timeout'`.
- `error_code`, `error_message`: Kiểu `TEXT`, mã lỗi chuẩn hóa và thông tin chi tiết khi truy vấn bị chặn hoặc gặp sự cố.
- `retry_count`: Kiểu `INT`, số lần tác tử tự động sửa lỗi câu lệnh SQL, mặc định `0` và giới hạn tối đa `3` lần ở giai đoạn nâng cao.
- `dry_run_bytes_scanned`: Kiểu `BIGINT`, số byte dự kiến quét từ bước `dry_run`.
- `actual_bytes_billed`: Kiểu `BIGINT`, số byte thực tế được BigQuery ghi nhận sau khi chạy xong.
- `job_id`: Kiểu `TEXT`, mã định danh tác vụ trên Google BigQuery phục vụ đối soát khi mất kết nối.
- `execution_time_ms`: Kiểu `INT`, tổng thời gian thực thi tính bằng mili giây.
- `row_count`: Kiểu `INT`, số lượng bản ghi trả về.
- `hitl_required`: Kiểu `BOOLEAN`, đánh dấu truy vấn có đi qua bước xác nhận HITL hay không.
- `hitl_approval_id`: Kiểu `UUID`, tham chiếu bản ghi phê duyệt tương ứng.
- `approved_by`: Kiểu `UUID`, định danh người dùng xác nhận thực thi.
- `feedback_rating`: Kiểu `SMALLINT`, nhận giá trị `1` khi người dùng đánh giá tích cực, `-1` khi đánh giá chưa đạt và `NULL` khi chưa phản hồi.
- `feedback_comment`: Kiểu `TEXT`, nhận xét bổ sung của người dùng.
- `created_at`: Kiểu `TIMESTAMPTZ`, mặc định `now()`.

#### 6. Bảng `schema_metadata` — Từ điển mô tả lược đồ và kho vector ngữ cảnh
Phục vụ trang quản trị lược đồ của Admin và tầng truy xuất bảng, cột liên quan bằng `pgvector`:
- `id`: Kiểu `UUID`, khóa chính.
- `table_name`: Kiểu `TEXT`, tên bảng trên BigQuery, ví dụ `'order_items'`.
- `column_name`: Kiểu `TEXT`, để `NULL` nếu bản ghi mô tả cấp bảng, hoặc ghi tên cột cụ thể nếu mô tả cấp cột.
- `data_type`: Kiểu `TEXT`, kiểu dữ liệu trên BigQuery như `'INT64'`, `'FLOAT64'`, `'STRING'`, `'TIMESTAMP'`.
- `business_name_vi`: Kiểu `TEXT`, tên gọi nghiệp vụ tiếng Việt của bảng hoặc cột.
- `description_vi`: Kiểu `TEXT`, giải thích chi tiết ý nghĩa nghiệp vụ và quy tắc kết hợp bảng bằng tiếng Việt.
- `sample_values`: Kiểu `JSONB`, danh sách các giá trị phân loại tiêu biểu hỗ trợ ánh xạ từ khóa lọc.
- `is_allowed`: Kiểu `BOOLEAN`, mặc định `true`. Quản trị viên đặt `false` đối với các cột thông tin cá nhân nhạy cảm như `email`, `street_address`, `ip_address` để loại khỏi ngữ cảnh cung cấp cho AI.
- `embedding`: Kiểu `vector(1536)`, vector biểu diễn ngữ nghĩa đánh chỉ mục `HNSW` với độ đo khoảng cách cosine.
- `updated_by`: Kiểu `UUID`, tham chiếu quản trị viên cập nhật gần nhất.
- `created_at`, `updated_at`: Kiểu `TIMESTAMPTZ`.

#### 7. Bảng `few_shot_examples` — Kho cặp câu hỏi và câu lệnh SQL mẫu
Lưu trữ các cặp câu hỏi tiếng Việt và câu lệnh BigQuery chuẩn đã kiểm chứng để cung cấp ví dụ mẫu theo ngữ cảnh cho tầng truy xuất `pgvector`, đồng thời thu nhận các truy vấn chất lượng cao từ phản hồi người dùng ở giai đoạn nâng cao:
- `id`: Kiểu `UUID`, khóa chính.
- `question_vi`: Kiểu `TEXT`, câu hỏi nghiệp vụ bằng tiếng Việt tự nhiên.
- `sql_query`: Kiểu `TEXT`, câu lệnh SQL chuẩn tương thích với kho `thelook_ecommerce_dw`.
- `tables_used`: Kiểu `TEXT[]`, danh sách các bảng tham gia trong câu truy vấn.
- `difficulty`: Kiểu `TEXT`, phân loại độ khó `'easy'`, `'medium'` hoặc `'hard'`.
- `source` nhận `curated`, `feedback` hoặc `admin`. Migration 009 đổi `user_feedback` thành `feedback`. Bản cũ chưa xác thực từ phản hồi chuyển sang `rejected` vì thiếu bằng chứng duyệt.
- `origin_query_id` liên kết lượt gốc. `original_question` lưu nguyên câu người dùng gõ, `question_vi` lưu câu đã làm rõ. Mẫu gốc có thể thiếu hai trường liên quan đến lượt hỏi.
- `sql_hash` là SHA-256 trên SQL chuẩn hóa giữ nguyên literal. Mỗi hash và mỗi lượt gốc chỉ được xuất hiện một lần. Dòng cũ thiếu hash được đối chiếu bằng SQL cho đến khi nạp lại.
- `status` chuyển từ `pending` sang `approved` hoặc `rejected`. Chỉ `approved` có thể chuyển sang `disabled` và ngược lại. Nạp lại seed giữ trạng thái cũ.
- `sample_rows` chứa tối đa 3 dòng kết quả đã lọc. `similar_example` là gợi ý tùy chọn. `feedback_withdrawn` đánh dấu lượt thích đã rút khi mẫu đang chờ.
- `is_verified`: Kiểu `BOOLEAN`, chỉ những bản ghi đã được xác thực `true` mới được đưa vào luồng truy xuất ngữ cảnh.
- `embedding`: Kiểu `vector(1536)`, vector biểu diễn của câu hỏi tiếng Việt đánh chỉ mục `HNSW`.
- `created_by`, `approved_by`, `reviewed_by` lần lượt là UUID của người gửi, người duyệt gần nhất và người thực hiện quyết định gần nhất. Email được tra khi hiển thị.
- `created_at`, `updated_at`: Kiểu `TIMESTAMPTZ`.

#### 8. Bảng `system_settings` — Tham số cấu hình vận hành
Cho phép quản trị viên điều chỉnh linh hoạt các ngưỡng bảo vệ mà không cần triển khai lại mã nguồn:
- `key`: Kiểu `TEXT`, khóa chính định danh tham số.
- `value`: Kiểu `JSONB`, giá trị cấu hình.
- `description`: Kiểu `TEXT`, mô tả mục đích tham số.
- `updated_by`: Kiểu `UUID`, người cập nhật cuối cùng.
- `updated_at`: Kiểu `TIMESTAMPTZ`.
- Các khóa cấu hình chuẩn gồm: `hitl_threshold_bytes` mặc định `52428800`, `max_bytes_billed` mặc định `209715200`, `default_result_limit` mặc định `1000`, `low_stock_threshold` mặc định `3` theo O-03 và `max_sql_retries` mặc định `3`. Số lần tự sửa lỗi còn chờ chốt tại Q-05.

> **Ghi chú về bảng lưu trạng thái của LangGraph:** Các bảng nội bộ phục vụ cơ chế tạm dừng và khôi phục luồng xử lý như `checkpoints`, `checkpoint_blobs` và `checkpoint_writes` do thư viện `langgraph-checkpoint-postgres` tự động quản lý trên cùng cơ sở dữ liệu PostgreSQL và liên kết với `chat_sessions.id` thông qua `thread_id`.

---

### 6.3. Snapshot lập kế hoạch truy vấn — `query_previews`

[Migration 002](../migrations/002_query_previews.sql) tạo bảng phục vụ API plan, đọc trạng thái và SSE. Mỗi dòng là một lượt hỏi. API hậu kiểm quyền sở hữu theo `user_id` khi đọc, cập nhật và tải lịch sử.

| Cột | Kiểu | Ý nghĩa |
| --- | --- | --- |
| `query_id` | UUID, khóa chính | Mã lượt hỏi |
| `user_id` | UUID | Chủ sở hữu lấy từ JWT đã xác minh |
| `conversation_id` | UUID | Gom các lượt trong cùng hội thoại |
| `created_at` | TIMESTAMPTZ | Mốc sắp xếp lịch sử |
| `revision` | INTEGER | Phiên bản nội bộ, tăng theo trạng thái để tránh ghi đè snapshot mới |
| `snapshot` | JSONB | Trạng thái và dữ liệu của lượt theo hợp đồng API |

Chỉ mục `(user_id, conversation_id, created_at DESC, query_id DESC)` phục vụ lịch sử. Bảng bật RLS và chỉ cấp quyền đọc, thêm, cập nhật cho `service_role`. Mã hội thoại ở bước preview do API quản lý. Việc nối với `chat_sessions` và `hitl_approvals` thuộc luồng thực thi.

## 7. Định hướng lớp mô hình ngữ nghĩa dbt ở giai đoạn nâng cao

Ở giai đoạn cơ bản trong Sprint 1 và Sprint 2, tác tử sinh truy vấn trực tiếp trên bảy bảng đã phân vùng tại kho `thelook_ecommerce_dw`. Sang Sprint 3, nhóm xây dựng thêm lớp mô hình `dbt` tại kho `querypilot-data01.thelook_marts` để đóng gói sẵn các công thức chuẩn từ `docs/business_glossary.md`:

| Tên mô hình `dbt` | Các bảng nguồn tham gia | Nội dung chuẩn hóa chính |
| :--- | :--- | :--- |
| `fct_order_items` | `order_items`, `orders`, `inventory_items` | Kết hợp sẵn giá vốn `cost`, lợi nhuận gộp `gross_profit`, cờ xác định doanh thu thuần `is_net_revenue` và số ngày giao hàng |
| `fct_inventory_status` | `inventory_items`, `products`, `distribution_centers` | Tổng hợp số lượng tồn kho sẵn bán `sold_at IS NULL` và giá trị tồn kho theo từng sản phẩm tại mỗi kho phân phối |
| `fct_web_sessions` | `events` | Tổng hợp hành trình theo từng phiên `session_id` và xác định bước chuyển đổi cao nhất đạt được trong phễu mua hàng |
| `dim_users` | `users`, `orders` | Chuẩn hóa phân khúc độ tuổi, quốc gia và bổ sung ngày mua hàng đầu tiên, gần nhất, đồng thời loại bỏ sẵn các cột định danh nhạy cảm |
| `dim_products` | `products`, `distribution_centers` | Kết hợp thông tin danh mục, thương hiệu, biên giá niêm yết và tên trung tâm phân phối phụ trách |

---

## 8. Trạng thái bàn giao cho các đầu việc liên quan

- [x] Hoàn tất khảo sát sáu bộ dữ liệu ứng viên và chốt miền dữ liệu `TheLook E-Commerce` gồm bảy bảng với hơn 3,2 triệu bản ghi.
- [x] Khởi tạo kho dữ liệu thực tế `querypilot-data01.thelook_ecommerce_dw` trên Google BigQuery kèm cấu hình phân vùng `RANGE_BUCKET` trên `created_ym`, gom cụm `CLUSTER BY` và kiểm chứng thực nghiệm ba kịch bản `dry_run`.
- [x] Khởi tạo tài khoản dịch vụ chỉ đọc trên Google Cloud IAM và bàn giao thông tin kết nối nội bộ cho nhóm phát triển Backend.
- [ ] Phân tích nghiệp vụ và Frontend đối chiếu mục 3 và mục 5 để hoàn thiện `docs/business_glossary.md`, `docs/user_stories.md` và `docs/user_journey.md`.
- [ ] Kiến trúc và Backend đối chiếu mục 4 và mục 6 để đồng bộ nguồn `querypilot-data01.thelook_ecommerce_dw`, hạn mức byte quét và lược đồ bảng kiểm toán trên Supabase.
- [x] Kiểm thử chất lượng và RAG hoàn thành thiết kế [evaluation_plan.md](evaluation_plan.md) và [rag_design.md](rag_design.md) tại Issue #4. Phần triển khai bộ đánh giá và lớp truy xuất `LlamaIndex` thực hiện trong Sprint 2.
