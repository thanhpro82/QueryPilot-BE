# 📖 Business Glossary — Từ điển Chỉ số Nghiệp vụ QueryPilot (`DATA-01`)

- **Phiên bản:** `v1.3` (`12/12/2026`) — chốt định nghĩa GMV (D-09), top N giữ hòa hạng bằng `RANK()` (M11, D-10), thêm tỷ lệ chuyển bước vào M28, nhãn nhóm tuổi dùng gạch ngắn (BE #48)
- **Phiên bản trước:** `v1.2` (`08/12/2026`) — đồng bộ BE #18: QC-10 (lời diễn giải và bản dự phòng), D-07 (hỏi lại tối đa 2 vòng), D-08 · `v1.1` (`06/12/2026`) — ngưỡng sắp hết hàng mặc định 3 theo O-03 (review PR #17 vòng 2)
- **Phụ trách:** **Hân** (`@Nghanle05` — Business Analyst + Frontend Dev)
- **Liên kết Issue:** [`QueryPilot-BE#2`](https://github.com/thanhpro82/QueryPilot-BE/issues/2)
- **Căn cứ:** [`PRD.md`](PRD.md) · [`data_model.md`](data_model.md) (Mục 3 & Mục 5) · [`safety_and_hitl.md`](safety_and_hitl.md) · [`api_spec.md`](api_spec.md)
- **Tài liệu cùng bộ:** [`user_journey.md`](user_journey.md) · [`user_stories.md`](user_stories.md)
- **Đối tượng sử dụng:**
  - **Vũ & Mai:** Đưa định nghĩa và công thức vào System Prompt, `schema_metadata` và `few_shot_examples` để Agent sinh SQL **đúng một nghĩa duy nhất** cho mỗi thuật ngữ.
  - **Mai (QA):** Dùng công thức tại đây làm **đáp án chuẩn (golden SQL)** cho bộ câu hỏi đánh giá Execution Accuracy.
  - **Hân & Mai (Sprint 3):** Dùng làm đặc tả đầu vào cho lớp `dbt` Semantic Model (`thelook_marts`).
  - **Thành (PM):** Dùng làm căn cứ nghiệm thu nghiệp vụ (UAT) — một câu hỏi hỏi lại nhiều lần phải ra cùng một con số.

> **Mục đích:** PRD §1 nêu rủi ro *"câu hỏi tiếng Việt đời thường hay mơ hồ, dễ sinh ra số liệu sai lệch giữa các lần hỏi"*. Từ điển này khóa **một định nghĩa và một công thức chuẩn** cho mỗi thuật ngữ kinh doanh tiếng Việt trên bộ dữ liệu **TheLook E-Commerce** đã chốt tại `data_model.md`.

---

## 1. Quy ước Chung (áp dụng cho mọi chỉ số)

| Mã | Quy ước | Nội dung chuẩn | Căn cứ |
| :--- | :--- | :--- | :--- |
| QC-01 | **Tiền tệ** | Mọi giá trị tiền (`sale_price`, `cost`, `retail_price`) là **USD**. Hiển thị dạng `$12,345.67`. **Không quy đổi sang VND** (dữ liệu không có tỷ giá). Câu diễn giải ghi rõ đơn vị "USD". | `data_model.md` §5.7 |
| QC-02 | **Múi giờ** | Mọi cột thời gian là `TIMESTAMP` **UTC**. Ngày/tháng/quý được tính theo UTC. | `data_model.md` §5.6 |
| QC-03 | **Kỳ thời gian** | Quý theo năm dương lịch: Q1 = T1–T3, Q2 = T4–T6, Q3 = T7–T9, Q4 = T10–T12. Tuần bắt đầu từ thứ Hai (`ISOWEEK`). | Quyết định BA (D-06) |
| QC-04 | **Ngày ghi nhận chỉ số bán hàng** | Doanh thu, số đơn, số sản phẩm bán được ghi nhận theo **ngày đặt hàng** (`order_items.created_at` / `orders.created_at`), không theo ngày giao. | Quyết định BA (D-05) |
| QC-05 | **Đếm đơn hàng** | Luôn dùng `COUNT(DISTINCT order_id)`. **Không dùng** `SUM(orders.num_of_item)` khi đã `JOIN` với `order_items` (lỗi nhân bản — fan-out). | `data_model.md` §5.4 |
| QC-06 | **Đếm lượt truy cập web** | Luôn dùng `COUNT(DISTINCT session_id)` vì `events.user_id` bị `NULL` với khách chưa đăng nhập. | `data_model.md` §5.5 |
| QC-07 | **Phép chia** | Mọi tỷ lệ dùng `SAFE_DIVIDE(...)` để tránh lỗi chia cho 0. Tỷ lệ hiển thị dạng phần trăm, làm tròn **1 chữ số thập phân**. Tiền làm tròn **2 chữ số**. | `data_model.md` §5.2 |
| QC-08 | **Lọc phân vùng** | Khi truy vấn trên bảng kho `thelook_ecommerce_dw`, mọi điều kiện thời gian phải kèm điều kiện trên cột `created_ym` (`YYYYMM`) để giảm `bytes scanned` (xem Mục 5). | `data_model.md` §3.2, §5.6 |
| QC-09 | **Dữ liệu nhạy cảm** | Không trả về thông tin nhận diện cá nhân, địa chỉ, email, IP (`users.first_name`, `users.last_name`, `users.email`, `users.street_address`, `users.postal_code`, `users.latitude`, `users.longitude`, `events.ip_address`) và **giá vốn** cho cả `Analyst` lẫn `Admin` trong khung chat. | `safety_and_hitl.md` mục 2 |
| QC-10 | **Giả định phải được nói ra** | Khi Agent áp dụng một định nghĩa mặc định (ví dụ "doanh thu" = Doanh thu thuần), **lời diễn giải bắt buộc nêu giả định đó** (ví dụ: *"đã loại đơn hủy và đơn hoàn trả"*). Lời diễn giải là 2–3 câu tiếng Việt do mô hình ngôn ngữ viết từ kết quả, nêu kết quả nổi bật và giả định đã áp dụng. Khi mô hình lỗi hoặc quá thời gian chờ, hệ thống dùng lời diễn giải dự phòng: nêu kết quả chính, nêu giả định nếu có (chờ KT-21); **bảng và biểu đồ vẫn hiển thị**. | Quyết định BA (D-08) |

> 📝 **Ký hiệu trong công thức:** `oi` = `order_items`, `o` = `orders`, `ii` = `inventory_items`, `p` = `products`, `dc` = `distribution_centers`, `u` = `users`, `e` = `events`. Công thức chỉ ghi **tên bảng**, không ghi tiền tố project/dataset (theo **Q-02** đã chốt: nguồn `thelook_ecommerce_dw`).

---

## 2. Từ điển Chỉ số (Metrics)

**Trạng thái:** ✅ Chốt — dùng ngay cho P0 · ⏳ Chờ chốt — xem Mục 6 · 🔵 P1 — chuẩn hóa thêm ở lớp `dbt` · 🚫 Chặn ở P0 — mở ở P1 theo quyết định ghi kèm

### 2.1. Nhóm Bán hàng & Doanh thu

Ba mức doanh thu lồng nhau theo `order_items.status` (từ rộng đến hẹp):

```text
GMV (loại Cancelled)  ⊇  Doanh thu thuần (loại Cancelled + Returned)  ⊇  Doanh thu đã hoàn tất (chỉ Complete)
```

| Mã | Thuật ngữ chuẩn | Người dùng hay gọi là | Định nghĩa nghiệp vụ | Công thức chuẩn (BigQuery) | Bảng / Cột nguồn | Trạng thái |
| :--- | :--- | :--- | :--- | :--- | :--- | :---: |
| **M01** | **Doanh thu thuần** *(MẶC ĐỊNH của "doanh thu")* | doanh thu, doanh số, tiền bán được, revenue | Tổng giá bán thực tế của các sản phẩm **đã bán thành công hoặc đang xử lý/giao**, **loại** sản phẩm bị hủy và bị hoàn trả | `SUM(oi.sale_price)` `WHERE oi.status NOT IN ('Cancelled', 'Returned')` | `order_items.sale_price`, `order_items.status` | ✅ |
| M02 | Tổng giá trị đặt hàng (GMV) | GMV, tổng giá trị đơn, giá trị đặt hàng | Tổng giá bán của mọi sản phẩm được đặt, **chỉ loại** sản phẩm bị hủy, **vẫn tính** sản phẩm bị hoàn trả. **Không đồng nghĩa với "doanh thu"** (xem D-09) | `SUM(oi.sale_price)` `WHERE oi.status != 'Cancelled'` | `order_items.sale_price`, `order_items.status` | ✅ |
| M03 | Doanh thu đã hoàn tất | doanh thu đã giao xong, doanh thu chốt | Tổng giá bán của sản phẩm **đã giao thành công và không bị trả** | `SUM(oi.sale_price)` `WHERE oi.status = 'Complete'` | `order_items.sale_price`, `order_items.status` | ✅ |
| M04 | Số đơn hàng | số đơn, bao nhiêu đơn, lượng đơn | Tổng số đơn được tạo trong kỳ, **mọi trạng thái** | `COUNT(DISTINCT o.order_id)` | `orders.order_id`, `orders.created_at` | ✅ |
| M05 | Số đơn hợp lệ | đơn thành công, đơn không hủy | Số đơn **không** ở trạng thái hủy hoặc hoàn trả | `COUNT(DISTINCT o.order_id)` `WHERE o.status NOT IN ('Cancelled', 'Returned')` | `orders.order_id`, `orders.status` | ✅ |
| M06 | Số sản phẩm bán ra | số lượng bán, sản lượng, bán được bao nhiêu cái | Số đơn vị sản phẩm bán ra (mỗi dòng `order_items` = 1 đơn vị), cùng bộ lọc với M01 | `COUNT(oi.id)` `WHERE oi.status NOT IN ('Cancelled', 'Returned')` | `order_items.id`, `order_items.status` | ✅ |
| M07 | Giá trị đơn hàng trung bình (AOV) | giá trị đơn trung bình, trung bình mỗi đơn, AOV | Doanh thu thuần chia cho số đơn có phát sinh doanh thu thuần | `SAFE_DIVIDE(SUM(oi.sale_price), COUNT(DISTINCT oi.order_id))` `WHERE oi.status NOT IN ('Cancelled', 'Returned')` | `order_items.sale_price`, `order_items.order_id` | ✅ |
| M08 | Giá bán trung bình mỗi sản phẩm | giá bán bình quân, đơn giá trung bình | Doanh thu thuần chia cho số sản phẩm bán ra | `SAFE_DIVIDE(SUM(oi.sale_price), COUNT(oi.id))` `WHERE oi.status NOT IN ('Cancelled', 'Returned')` | `order_items.sale_price` | ✅ |
| M09 | Tỷ lệ hủy đơn | tỷ lệ hủy, bao nhiêu % đơn bị hủy | Phần trăm số đơn bị hủy trên tổng số đơn | `SAFE_DIVIDE(COUNT(DISTINCT IF(o.status = 'Cancelled', o.order_id, NULL)), COUNT(DISTINCT o.order_id)) * 100` | `orders.status`, `orders.order_id` | ✅ |
| M10 | Tỷ lệ hoàn trả | tỷ lệ trả hàng, tỷ lệ return | Phần trăm **sản phẩm** bị trả lại trên tổng sản phẩm đã bán (không tính sản phẩm bị hủy) | `SAFE_DIVIDE(COUNTIF(oi.status = 'Returned'), COUNTIF(oi.status != 'Cancelled')) * 100` | `order_items.status` | ✅ |
| M11 | Sản phẩm bán chạy | bán chạy, top sản phẩm, best seller | Xếp hạng sản phẩm theo **một** tiêu chí: số lượng (M06) **hoặc** doanh thu (M01). **Giữ các mục hòa hạng** ở vị trí thứ N nên kết quả có thể nhiều hơn N dòng; khi đó lời diễn giải nêu rõ có hòa hạng (xem D-10) | `RANK() OVER (ORDER BY <M06 hoặc M01> DESC) <= N` (mặc định `N = 10`); top N trong từng nhóm thêm `PARTITION BY <nhóm>`. **Không dùng** `LIMIT N` hay `ROW_NUMBER()` | `order_items`, `products.name` | ✅ *(Agent hỏi lại tiêu chí — xem D-07)* |

### 2.2. Nhóm Lợi nhuận (phụ thuộc cột giá vốn `cost`)

| Mã | Thuật ngữ chuẩn | Người dùng hay gọi là | Định nghĩa nghiệp vụ | Công thức chuẩn (BigQuery) | Bảng / Cột nguồn | Trạng thái |
| :--- | :--- | :--- | :--- | :--- | :--- | :---: |
| M12 | Giá vốn hàng bán (COGS) | giá vốn, chi phí hàng bán | Tổng giá vốn của các sản phẩm tính trong Doanh thu thuần | `SUM(ii.cost)` với `JOIN inventory_items ii ON oi.inventory_item_id = ii.id` `WHERE oi.status NOT IN ('Cancelled', 'Returned')` | `inventory_items.cost` | 🚫 P0 chặn · P1 qua `thelook_marts` (**Q-01**) |
| M13 | Lợi nhuận gộp | lãi gộp, lợi nhuận, tiền lời | Doanh thu thuần trừ giá vốn hàng bán | `SUM(oi.sale_price - ii.cost)` (cùng `JOIN` và bộ lọc với M12) | `order_items.sale_price`, `inventory_items.cost` | 🚫 P0 chặn · P1 qua `thelook_marts` (**Q-01**) |
| M14 | Biên lợi nhuận gộp (%) | biên lợi nhuận, margin, tỷ suất lợi nhuận | Lợi nhuận gộp chia cho Doanh thu thuần | `SAFE_DIVIDE(SUM(oi.sale_price - ii.cost), SUM(oi.sale_price)) * 100` | như M13 | 🚫 P0 chặn · P1 qua `thelook_marts` (**Q-01**) |

### 2.3. Nhóm Tồn kho

> ⚠️ **Đặc điểm dữ liệu:** TheLook **không có** cột "số lượng tồn" hay "ngưỡng đặt hàng lại". Mỗi dòng `inventory_items` là **1 đơn vị hàng vật lý**; dòng có `sold_at IS NULL` là hàng **còn trong kho**. Độ hạt chuẩn để tính tồn kho là **(sản phẩm × kho phân phối)** = (`product_id`, `product_distribution_center_id`) — xem D-03.

| Mã | Thuật ngữ chuẩn | Người dùng hay gọi là | Định nghĩa nghiệp vụ | Công thức chuẩn (BigQuery) | Bảng / Cột nguồn | Trạng thái |
| :--- | :--- | :--- | :--- | :--- | :--- | :---: |
| **M15** | **Tồn kho hiện tại** | tồn kho, còn bao nhiêu hàng, hàng trong kho, stock | Số đơn vị sản phẩm chưa bán, đang nằm tại kho phân phối | `COUNTIF(ii.sold_at IS NULL)` `GROUP BY ii.product_id, ii.product_distribution_center_id` | `inventory_items.sold_at`, `inventory_items.product_id`, `inventory_items.product_distribution_center_id` | ✅ |
| **M16** | **Sản phẩm sắp hết hàng** | sắp hết hàng, tồn thấp, cần nhập thêm, low stock | Cặp (sản phẩm, kho) có tồn kho hiện tại **thấp hơn ngưỡng đang cấu hình** `low_stock_threshold` (mặc định **3 đơn vị** theo O-03, Admin cấu hình được) — **bao gồm cả cặp đã về 0** | `SELECT product_id, product_distribution_center_id, COUNTIF(sold_at IS NULL) AS ton_kho FROM inventory_items GROUP BY 1, 2 HAVING ton_kho < low_stock_threshold` (giá trị cấu hình tại thời điểm plan, mặc định 3) | như M15 | ✅ *(ngưỡng mặc định 3 — Q-03, O-03)* |
| M17 | Giá trị tồn kho (theo giá niêm yết) | giá trị hàng tồn, tồn kho bao nhiêu tiền | Tổng giá bán lẻ niêm yết của các đơn vị còn trong kho | `SUM(ii.product_retail_price)` `WHERE ii.sold_at IS NULL` | `inventory_items.product_retail_price` | ✅ |
| M18 | Tuổi tồn kho trung bình (ngày) | hàng tồn lâu, tồn bao lâu, hàng chậm bán | Số ngày trung bình kể từ khi nhập kho của các đơn vị chưa bán | `AVG(DATE_DIFF(CURRENT_DATE(), DATE(ii.created_at), DAY))` `WHERE ii.sold_at IS NULL` | `inventory_items.created_at`, `inventory_items.sold_at` | ✅ |
| M19 | Số ngày bán được hàng trung bình | bao lâu thì bán được, vòng quay hàng | Số ngày trung bình từ lúc nhập kho đến lúc bán, với các đơn vị đã bán | `AVG(DATE_DIFF(DATE(ii.sold_at), DATE(ii.created_at), DAY))` `WHERE ii.sold_at IS NOT NULL` | `inventory_items.created_at`, `inventory_items.sold_at` | ✅ |

> 🔎 **Bẫy dữ liệu của M16:** Nếu lọc `WHERE sold_at IS NULL` **trước** khi `GROUP BY`, những cặp (sản phẩm, kho) đã **hết sạch (tồn = 0)** sẽ biến mất khỏi kết quả — đúng những sản phẩm cần cảnh báo nhất. Bắt buộc dùng `COUNTIF(sold_at IS NULL)` trên toàn bộ dòng rồi mới `HAVING`. Ví dụ few-shot cho Agent cần thể hiện đúng cách này. Công thức này **điều chỉnh** gợi ý tại `data_model.md` §5.3 (vốn lọc `sold_at IS NULL` trước khi đếm) — đề nghị Mai cập nhật §5.3 cho thống nhất.

### 2.4. Nhóm Vận hành & Giao hàng

| Mã | Thuật ngữ chuẩn | Người dùng hay gọi là | Định nghĩa nghiệp vụ | Công thức chuẩn (BigQuery) | Bảng / Cột nguồn | Trạng thái |
| :--- | :--- | :--- | :--- | :--- | :--- | :---: |
| M20 | Thời gian giao hàng trung bình (ngày) | giao hàng mất bao lâu, lead time, thời gian giao | Số ngày trung bình từ lúc đặt đến lúc khách nhận hàng, với các đơn đã giao | `AVG(TIMESTAMP_DIFF(o.delivered_at, o.created_at, HOUR)) / 24` `WHERE o.delivered_at IS NOT NULL` | `orders.created_at`, `orders.delivered_at` | ✅ |
| M21 | Thời gian xử lý đơn trung bình (ngày) | bao lâu thì xuất kho, thời gian chuẩn bị hàng | Số ngày trung bình từ lúc đặt đến lúc bàn giao vận chuyển | `AVG(TIMESTAMP_DIFF(o.shipped_at, o.created_at, HOUR)) / 24` `WHERE o.shipped_at IS NOT NULL` | `orders.created_at`, `orders.shipped_at` | ✅ |
| M22 | Số đơn đang chờ giao | đơn tồn đọng, đơn chưa giao | Số đơn đang ở trạng thái xử lý hoặc đang vận chuyển | `COUNT(DISTINCT o.order_id)` `WHERE o.status IN ('Processing', 'Shipped')` | `orders.status` | ✅ |

### 2.5. Nhóm Khách hàng

| Mã | Thuật ngữ chuẩn | Người dùng hay gọi là | Định nghĩa nghiệp vụ | Công thức chuẩn (BigQuery) | Bảng / Cột nguồn | Trạng thái |
| :--- | :--- | :--- | :--- | :--- | :--- | :---: |
| M23 | Khách hàng mới | khách mới, người dùng mới đăng ký | Số tài khoản đăng ký trong kỳ | `COUNT(u.id)` theo `u.created_at` | `users.id`, `users.created_at` | ✅ |
| M24 | Khách hàng mua hàng | số khách mua, người mua | Số khách hàng khác nhau có ít nhất 1 sản phẩm tính trong Doanh thu thuần | `COUNT(DISTINCT oi.user_id)` `WHERE oi.status NOT IN ('Cancelled', 'Returned')` | `order_items.user_id` | ✅ |
| M25 | Doanh thu trung bình mỗi khách | chi tiêu trung bình mỗi khách | Doanh thu thuần chia cho số khách hàng mua hàng | `SAFE_DIVIDE(SUM(oi.sale_price), COUNT(DISTINCT oi.user_id))` (bộ lọc như M01) | `order_items` | ✅ |

### 2.6. Nhóm Hành vi Web & Chuyển đổi

| Mã | Thuật ngữ chuẩn | Người dùng hay gọi là | Định nghĩa nghiệp vụ | Công thức chuẩn (BigQuery) | Bảng / Cột nguồn | Trạng thái |
| :--- | :--- | :--- | :--- | :--- | :--- | :---: |
| M26 | Số phiên truy cập | lượt truy cập, lượt vào web, traffic, session | Số phiên truy cập web khác nhau | `COUNT(DISTINCT e.session_id)` | `events.session_id` | ✅ |
| M27 | Tỷ lệ chuyển đổi phiên | tỷ lệ chuyển đổi, conversion rate, tỷ lệ mua hàng | Phần trăm phiên có ít nhất 1 sự kiện mua hàng | `SAFE_DIVIDE(COUNT(DISTINCT IF(e.event_type = 'purchase', e.session_id, NULL)), COUNT(DISTINCT e.session_id)) * 100` | `events.session_id`, `events.event_type` | ✅ |
| M28 | Phễu chuyển đổi | phễu, funnel, khách rớt ở bước nào, xem xong có thêm giỏ không | Số phiên đạt tới từng bước: `home` → `department` → `product` → `cart` → `purchase`. **Tỷ lệ chuyển bước** từ bước A sang bước B = số phiên ở bước B chia cho số phiên ở bước A | `COUNT(DISTINCT IF(e.event_type = '<bước>', e.session_id, NULL))` cho từng bước. Tỷ lệ chuyển bước: `SAFE_DIVIDE(<số phiên bước B>, <số phiên bước A>) * 100` | `events.event_type`, `events.session_id` | ✅ |
| M29 | Tỷ lệ bỏ giỏ hàng | bỏ giỏ, thêm giỏ mà không mua | Phần trăm phiên có sự kiện `cart` nhưng không có `purchase` | `SAFE_DIVIDE(COUNT(DISTINCT IF(e.event_type = 'cart', e.session_id, NULL)) - COUNT(DISTINCT IF(e.event_type = 'purchase', e.session_id, NULL)), COUNT(DISTINCT IF(e.event_type = 'cart', e.session_id, NULL))) * 100` | `events.event_type`, `events.session_id` | ✅ |

> 💸 **Lưu ý chi phí:** Bảng `events` là bảng lớn nhất (~2,43 triệu dòng). Câu hỏi về M26–M29 **không giới hạn thời gian** quét khoảng 139 MiB (145,52 MB; ước tính theo dry-run) và sẽ kích hoạt bước duyệt HITL (theo kết quả đo trong `data_model.md` §4.2). Agent nên gợi ý người dùng giới hạn kỳ thời gian.

---

## 3. Chiều Phân tích (Dimensions) & Ánh xạ "Theo …"

| Người dùng nói "theo …" | Cột dữ liệu chuẩn | Ghi chú |
| :--- | :--- | :--- |
| quốc gia, nước | `users.country` | Địa lý của **khách hàng**. Giá trị tiếng Anh (xem Mục 4.5). *Truy vấn theo cột này phụ thuộc việc BE mở bảng `users` (KT-20), chưa dùng cho demo.* |
| bang, tỉnh, tiểu bang | `users.state` | |
| thành phố | `users.city` | |
| kho, trung tâm phân phối, kho hàng | `distribution_centers.name` | 10 kho tại Hoa Kỳ. Với tồn kho dùng `inventory_items.product_distribution_center_id`; với đơn bán dùng `products.distribution_center_id`. |
| **khu vực, vùng, miền** | — **(mơ hồ)** | **Agent hỏi lại** người dùng muốn theo *quốc gia của khách hàng* hay theo *kho phân phối* (D-04). Dữ liệu **không có** khái niệm Miền Bắc/Trung/Nam. *Các phương án trả lời phụ thuộc việc BE mở bảng `users` (KT-20), chưa dùng cho demo.* |
| danh mục, loại hàng, nhóm hàng | `products.category` | 26 danh mục (Mục 4.3). Bảng tồn kho dùng `inventory_items.product_category`. |
| ngành hàng, nam/nữ (về sản phẩm) | `products.department` | `'Men'`, `'Women'` |
| thương hiệu, hãng | `products.brand` | > 2.700 thương hiệu |
| sản phẩm, mặt hàng, mã hàng | `products.name` / `products.id` | |
| giới tính khách hàng | `users.gender` | `'M'`, `'F'` |
| độ tuổi, nhóm tuổi | `users.age` → nhóm tuổi (Mục 4.6) | |
| kênh, nguồn khách hàng | `users.traffic_source` | Nguồn khách **đăng ký** tài khoản. *Truy vấn theo cột này phụ thuộc việc BE mở bảng `users` (KT-20), chưa dùng cho demo.* |
| nguồn truy cập (của phiên web) | `events.traffic_source` | Nguồn của **từng phiên** — khác với nguồn đăng ký |
| trình duyệt | `events.browser` | |
| trạng thái đơn | `orders.status` / `order_items.status` | Mục 4.1 |
| ngày / tuần / tháng / quý / năm | `DATE(created_at)`; `DATE_TRUNC(DATE(created_at), <đơn vị>)` với đơn vị là `WEEK(MONDAY)`, `MONTH`, `QUARTER` hoặc `YEAR` | Theo QC-02, QC-03, QC-04 |

---

## 4. Ánh xạ Giá trị Tiếng Việt → Giá trị trong Dữ liệu

> Giá trị trong các cột phân loại đều bằng **tiếng Anh** (`data_model.md` §5.7). Agent phải ánh xạ từ tiếng Việt sang đúng giá trị dưới đây; giá trị trả về trong bảng kết quả được hiển thị kèm nhãn tiếng Việt.

### 4.1. Trạng thái đơn hàng (`orders.status`, `order_items.status`)

| Tiếng Việt | Giá trị dữ liệu | Ý nghĩa |
| :--- | :--- | :--- |
| đang xử lý, chờ xử lý | `'Processing'` | Đã đặt, chưa xuất kho |
| đang giao, đã gửi hàng | `'Shipped'` | Đã bàn giao vận chuyển, khách chưa nhận |
| hoàn tất, đã giao, thành công | `'Complete'` | Khách đã nhận hàng, không trả |
| đã hủy, đơn hủy | `'Cancelled'` | Bị hủy trước khi giao |
| hoàn trả, trả hàng, bị trả lại | `'Returned'` | Khách đã nhận rồi trả lại |

### 4.2. Ngành hàng & Giới tính

| Tiếng Việt | Cột | Giá trị |
| :--- | :--- | :--- |
| thời trang nam, đồ nam, hàng nam | `products.department` | `'Men'` |
| thời trang nữ, đồ nữ, hàng nữ | `products.department` | `'Women'` |
| khách nam | `users.gender` / `orders.gender` | `'M'` |
| khách nữ | `users.gender` / `orders.gender` | `'F'` |

### 4.3. Danh mục sản phẩm (`products.category`)

| Tiếng Việt | Giá trị dữ liệu | | Tiếng Việt | Giá trị dữ liệu |
| :--- | :--- | :- | :--- | :--- |
| phụ kiện | `'Accessories'` | | quần legging | `'Leggings'` |
| đồ thể thao | `'Active'` | | đồ bầu | `'Maternity'` |
| áo blazer, áo khoác vest | `'Blazers & Jackets'` | | áo khoác, áo choàng | `'Outerwear & Coats'` |
| bộ quần áo, set đồ | `'Clothing Sets'` | | quần dài | `'Pants'` |
| váy, đầm | `'Dresses'` | | quần dài & quần lửng | `'Pants & Capris'` |
| áo hoodie, áo nỉ | `'Fashion Hoodies & Sweatshirts'` | | đồ ngoại cỡ, big size | `'Plus'` |
| đồ lót, nội y | `'Intimates'` | | quần short, quần đùi | `'Shorts'` |
| quần jean, quần bò | `'Jeans'` | | chân váy | `'Skirts'` |
| áo liền quần, jumpsuit | `'Jumpsuits & Rompers'` | | đồ ngủ, đồ mặc nhà | `'Sleep & Lounge'` |
| tất, vớ | `'Socks'` | | áo len | `'Sweaters'` |
| tất & vớ da | `'Socks & Hosiery'` | | đồ bơi | `'Swim'` |
| bộ vest | `'Suits'` | | áo thun, áo phông | `'Tops & Tees'` |
| vest & áo khoác thể thao | `'Suits & Sport Coats'` | | quần lót, đồ lót nam | `'Underwear'` |

> ✅ **Kiểm chứng:** Danh sách 26 danh mục trên cần được Mai xác nhận bằng `SELECT DISTINCT category FROM products ORDER BY 1` trước khi nạp vào `schema_metadata.sample_values`. Khi một từ tiếng Việt khớp **nhiều** danh mục (ví dụ "áo khoác" → `Outerwear & Coats` và `Blazers & Jackets`; "tất" → `Socks` và `Socks & Hosiery`), Agent lấy **tất cả** danh mục khớp và nêu rõ trong lời diễn giải.

### 4.4. Hành vi web (`events.event_type`) & Nguồn truy cập

| Tiếng Việt | Cột | Giá trị |
| :--- | :--- | :--- |
| vào trang chủ | `events.event_type` | `'home'` |
| xem ngành hàng | `events.event_type` | `'department'` |
| xem sản phẩm | `events.event_type` | `'product'` |
| thêm vào giỏ | `events.event_type` | `'cart'` |
| mua hàng, thanh toán | `events.event_type` | `'purchase'` |
| hủy (trên web) | `events.event_type` | `'cancel'` |
| tìm kiếm / Google | `users.traffic_source` = `'Search'` · `events.traffic_source` = `'Adwords'` | Hai cột có bộ giá trị **khác nhau** |
| tự nhiên, organic | `'Organic'` (cả hai cột) | |
| Facebook | `'Facebook'` (cả hai cột) | |
| email | `'Email'` (cả hai cột) | |
| quảng cáo hiển thị, banner | `users.traffic_source` = `'Display'` | |
| YouTube | `events.traffic_source` = `'YouTube'` | |

### 4.5. Quốc gia (`users.country`)

| Tiếng Việt | Giá trị dữ liệu | | Tiếng Việt | Giá trị dữ liệu |
| :--- | :--- | :- | :--- | :--- |
| Trung Quốc | `'China'` | | Đức | `'Germany'` |
| Mỹ, Hoa Kỳ | `'United States'` | | Tây Ban Nha | `'Spain'` |
| Brazil | `'Brasil'` *(đúng chính tả trong dữ liệu)* | | Nhật Bản | `'Japan'` |
| Hàn Quốc | `'South Korea'` | | Pháp | `'France'` |
| Anh | `'United Kingdom'` | | *(quốc gia khác)* | Mai bổ sung từ `SELECT DISTINCT country` |

### 4.6. Nhóm tuổi khách hàng (dùng cho `users.age` và `dim_users.age_group` ở P1)

| Nhãn | Điều kiện |
| :--- | :--- |
| Dưới 18 | `age < 18` |
| 18-24 | `age BETWEEN 18 AND 24` |
| 25-34 | `age BETWEEN 25 AND 34` |
| 35-44 | `age BETWEEN 35 AND 44` |
| 45-54 | `age BETWEEN 45 AND 54` |
| 55 trở lên | `age >= 55` |

> Nhãn dùng gạch ngắn (`18-24`). Kết quả theo nhóm tuổi sắp theo tuổi tăng dần (ví dụ `ORDER BY MIN(age)`), không sắp theo chữ của nhãn, để "Dưới 18" đứng đầu. Ghi rõ điều kiện `age >= 55` cho nhóm cuối thay vì dùng `ELSE`.

---

## 5. Ánh xạ Kỳ Thời gian

Cột thời gian chuẩn theo chỉ số: **bán hàng** → `order_items.created_at` / `orders.created_at`; **tồn kho** → `inventory_items.created_at` / `sold_at`; **web** → `events.created_at`; **khách hàng mới** → `users.created_at`.

| Người dùng nói | Điều kiện trên `created_at` | Điều kiện phân vùng kèm theo (`created_ym`) |
| :--- | :--- | :--- |
| "tháng 9/2025" | `created_at >= TIMESTAMP('2025-09-01') AND created_at < TIMESTAMP('2025-10-01')` | `created_ym = 202509` |
| "quý 3/2025", "Q3 2025" | `created_at >= TIMESTAMP('2025-07-01') AND created_at < TIMESTAMP('2025-10-01')` | `created_ym BETWEEN 202507 AND 202509` |
| "năm 2025" | `created_at >= TIMESTAMP('2025-01-01') AND created_at < TIMESTAMP('2026-01-01')` | `created_ym BETWEEN 202501 AND 202512` |
| "từ ngày 10 đến 20/9/2025" | `created_at >= TIMESTAMP('2025-09-10') AND created_at < TIMESTAMP('2025-09-21')` | `created_ym = 202509` |
| "tháng này", "quý này", "năm nay" | Tính từ `CURRENT_DATE('UTC')` | Tính tương ứng từ `CURRENT_DATE('UTC')` |
| "tháng trước", "quý trước", "năm ngoái" | Kỳ liền trước kỳ hiện tại | Tương ứng |
| "30 ngày qua", "gần đây" | `created_at >= TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 30 DAY)` | `created_ym >=` tháng chứa ngày bắt đầu |
| "từ trước đến nay", "toàn bộ" | Không lọc thời gian | Không lọc → **có thể kích hoạt HITL hoặc bị chặn** do quét lớn |
| **Không nhắc đến thời gian** | — | **Agent hỏi lại kỳ thời gian** (D-07) |

> 📌 Điều kiện `created_ym` chỉ áp dụng khi Agent truy vấn bảng đã phân vùng `thelook_ecommerce_dw` (**Q-02** đã chốt bảng này là nguồn mặc định).

---

## 6. Nhật ký Quyết định & Câu hỏi Mở

### 6.1. Quyết định nghiệp vụ đã chốt (BA)

| Mã | Vấn đề | Quyết định | Lý do | Ảnh hưởng tới |
| :--- | :--- | :--- | :--- | :--- |
| **D-01** | "Doanh thu" không kèm định nghĩa thì tính thế nào? | **Doanh thu thuần (M01)** = loại `Cancelled` và `Returned`. Định nghĩa thêm GMV (M02) và Doanh thu đã hoàn tất (M03) làm thuật ngữ riêng. | Người dùng chính là nhân viên kinh doanh (PRD §3), cần "doanh số bán ra thực" gồm cả đơn đang xử lý/đang giao; chỉ tính `Complete` sẽ làm các tháng gần nhất thấp bất thường do đơn chưa giao xong. Một định nghĩa mặc định duy nhất giúp số liệu nhất quán giữa các lần hỏi (PRD §1). | Prompt, golden SQL bộ Eval, `dbt fct_order_items.is_net_revenue` |
| **D-02** | Ngưỡng "sắp hết hàng" | Tồn kho hiện tại **< ngưỡng đang cấu hình** (`low_stock_threshold`, mặc định **3 đơn vị**), tính theo cặp (sản phẩm × kho), gồm cả cặp đã về 0. Admin cấu hình được. | Dữ liệu không có ngưỡng đặt hàng lại; ban đầu BA đề xuất 10. Số đo O-03 (`evaluation_plan.md`, 05/12/2026, kho Chicago): ngưỡng 10 đánh dấu 1.835/3.927 sản phẩm (47%), mất ý nghĩa cảnh báo; ngưỡng 3 đánh dấu 83 sản phẩm (2%). PM chốt mặc định 3 (PR #19). | M16, trang Admin, `system_settings` |
| **D-03** | Tồn kho tính theo độ hạt nào? | Theo cặp **(sản phẩm × kho phân phối)**. Có thể cộng gộp lên sản phẩm hoặc kho khi người dùng yêu cầu. | 10 kho ở các bang khác nhau: một kho hết hàng thì kho đó không giao được dù kho khác còn. | M15, M16, `dbt fct_inventory_status` |
| **D-04** | "Khu vực / vùng / miền" | **Không tự đoán** — Agent hỏi lại: theo quốc gia của khách hàng hay theo kho phân phối. *Truy vấn theo quốc gia của khách hàng phụ thuộc việc BE mở bảng `users` (KT-20), chưa dùng cho demo.* | Dữ liệu có 3 loại địa lý khác nhau (khách hàng, phiên web, kho); đoán sai sẽ trả số liệu sai bản chất. | Luồng 2 trong `user_journey.md` |
| **D-05** | Doanh thu ghi nhận theo ngày nào? | Theo **ngày đặt hàng** (`created_at`). | Có sẵn với mọi dòng (ngày giao bị `NULL` với đơn chưa giao); khớp cột phân vùng `created_ym`. | Mọi chỉ số bán hàng |
| **D-06** | Quý, tuần, múi giờ | Quý dương lịch; tuần bắt đầu thứ Hai; múi giờ UTC. | Dữ liệu lưu UTC; tránh lệch số giữa các lần hỏi. | Mục 5 |
| **D-07** | Khi nào Agent hỏi lại, khi nào tự giả định? | **Hỏi lại** khi: thiếu kỳ thời gian; dùng từ đa nghĩa ("khu vực", "bán chạy"). **Tự giả định** khi: từ khớp thuật ngữ có định nghĩa mặc định; câu hỏi nối tiếp kế thừa ngữ cảnh lượt trước. Tối đa **2 vòng hỏi lại** cho một câu hỏi; mỗi vòng 1–2 câu ngắn kèm 2–3 phương án. Hết 2 vòng: nếu đủ căn cứ thì chạy với giả định mặc định và nêu giả định trong lời diễn giải (D-08); nếu không đủ căn cứ thì bị chặn (`INVALID_REQUEST`), thông báo nêu điều hệ thống đã hiểu và gợi ý viết lại câu hỏi. | Cân bằng giữa chính xác và trải nghiệm; yêu cầu "hỏi lại khi thiếu kỳ thời gian" của Issue #2. Giới hạn 2 vòng theo BE #18 (08/12). | `user_journey.md` §Luồng 2 |
| **D-08** | Minh bạch giả định | Lời diễn giải luôn nêu định nghĩa và kỳ thời gian đã áp dụng, kể cả khi hết 2 vòng hỏi lại và hệ thống chạy với giả định mặc định (D-07). Lời diễn giải dự phòng (khi mô hình lỗi hoặc quá thời gian chờ) nêu kết quả chính, nêu giả định nếu có (chờ KT-21). | Người dùng kiểm tra được con số; giảm hiểu nhầm. | Lời diễn giải (`insight`) |
| **D-09** | GMV tính thế nào, có giống "doanh thu" không? | **GMV (M02)** = `SUM(oi.sale_price)` **chỉ loại `Cancelled`**, **vẫn tính `Returned`**. GMV **không** phải doanh thu: "doanh thu" không kèm định nghĩa luôn là Doanh thu thuần (M01, D-01). | Sản phẩm bị hoàn trả vẫn là giao dịch đã phát sinh; sản phẩm bị hủy thì chưa từng bán được. Giữ đúng quan hệ GMV ⊇ Doanh thu thuần ⊇ Doanh thu đã hoàn tất (Mục 2.1). Thí nghiệm #21: câu E02 "GMV tháng 9/2025" sai ở mọi lần chạy vì mô hình tính GMV giống Doanh thu thuần (`NOT IN ('Cancelled', 'Returned')`); prompt thí nghiệm chưa định nghĩa GMV và `data_model.md` §5 ghi GMV tính trên toàn bộ đơn. | M02, prompt, bộ đánh giá E02, `data_model.md` §5 (Mai cập nhật) |
| **D-10** | Câu hỏi "top N" xử lý hòa hạng thế nào? | Dùng `RANK() ... <= N`, **giữ mọi mục hòa hạng** ở vị trí thứ N; lời diễn giải nêu khi kết quả nhiều hơn N dòng vì hòa hạng. Không dùng `LIMIT N` hay `ROW_NUMBER()`. | Cắt đúng N dòng buộc phải chọn ngẫu nhiên giữa các mục bằng điểm, cùng câu hỏi có thể ra kết quả khác nhau. Khớp quy tắc 5 mục 3.2 của `evaluation_plan.md` (đáp án H01, H07, H10 dùng `RANK()`); ví dụ few-shot dạy `LIMIT` sẽ làm câu trả lời thiếu dòng và bị chấm sai. | M11, ví dụ few-shot FS10, FS28, FS29, FS30, bộ đánh giá |

### 6.2. Câu hỏi mở cần chốt (ngoài thẩm quyền BA)

| Mã | Câu hỏi | Bối cảnh / Mâu thuẫn | Đề xuất của BA | Người chốt | Trạng thái |
| :--- | :--- | :--- | :--- | :--- | :---: |
| **Q-01** | Agent có được tính **chỉ số tổng hợp** dùng giá vốn (M12–M14) không? | `safety_and_hitl.md` mục 2 chặn "giá vốn trong chat" cho cả 2 vai trò; `data_model.md` §5.2 lại định nghĩa Lợi nhuận gộp từ `inventory_items.cost`. | Cho phép **chỉ số tổng hợp** (tổng lợi nhuận gộp, biên lợi nhuận %) ở mức nhóm (danh mục, kho, tháng); **vẫn chặn** hiển thị giá vốn của từng sản phẩm / từng dòng. Nếu không được chấp thuận, chuyển M12–M14 sang P1 hoặc chỉ cho `Admin`. | Vũ, Thành | ✅ **Đã chốt (PM):** P0 chặn giá vốn kể cả tổng hợp (`ACCESS_DENIED`, cả `Analyst` lẫn `Admin`); P1 cung cấp chỉ số tổng hợp qua lớp `dbt` `thelook_marts` |
| **Q-02** | Agent truy vấn bảng nào: `bigquery-public-data.thelook_ecommerce` hay `querypilot-data01.thelook_ecommerce_dw`? | `safety_and_hitl.md` và `api_spec.md` dùng bảng công khai; `data_model.md` §4.1 dùng bảng DW có cột phân vùng `created_ym` và đã đo `dry_run` trên đó. | Dùng **bảng DW** để tận dụng `created_ym` giảm `bytes scanned`, khớp số đo ngưỡng HITL. | Vũ, Mai | ✅ **Đã chốt:** nguồn mặc định `querypilot-data01.thelook_ecommerce_dw` (`safety_and_hitl.md`) |
| **Q-03** | Ngưỡng "sắp hết hàng" 10 đơn vị có hợp lý với dữ liệu thực tế không? | Đã đo tại O-03 (`evaluation_plan.md`, 05/12/2026): trung vị tồn mỗi sản phẩm ở kho Chicago là 10, lớn nhất 32. | Mai chạy truy vấn bên dưới; chọn ngưỡng sao cho khoảng 10–20% cặp (sản phẩm, kho) thấp nhất được cảnh báo. | Mai, Hân | ✅ **Đã chốt (PM, O-03, PR #19):** mặc định 3. Ngưỡng 10 đánh dấu 47% sản phẩm, ngưỡng 3 đánh dấu 2% (thấp hơn mức 10–20% BA đề xuất ban đầu, PM chấp nhận để cảnh báo có ý nghĩa) |
| **Q-04** | Lưu ngưỡng "sắp hết hàng" ở đâu để Admin cấu hình? | `system_settings` (`data_model.md` §6.2 mục 8) chưa có khóa này. | Thêm khóa `low_stock_threshold`, mặc định `3` (O-03). | Vũ, Mai | ✅ **Đã chốt:** khóa `low_stock_threshold` trong `GET/PATCH /admin/settings`, mặc định **3** theo quyết định O-03 của PM (PR #19). `api_spec.md` đã đồng bộ mặc định 3 |

Truy vấn kiểm chứng cho **Q-03** (đã chạy, kết quả tại O-03 trong `evaluation_plan.md`):

```sql
SELECT APPROX_QUANTILES(ton_kho, 10) AS phan_vi_ton_kho
FROM (
  SELECT product_id, product_distribution_center_id,
         COUNTIF(sold_at IS NULL) AS ton_kho
  FROM `thelook_ecommerce_dw.inventory_items`
  GROUP BY 1, 2
);
```

---

## 7. Câu hỏi Mẫu → Thuật ngữ áp dụng (đầu vào cho Few-shot & Eval)

| Câu hỏi tiếng Việt | Thuật ngữ / Quy tắc áp dụng | Hành vi kỳ vọng |
| :--- | :--- | :--- |
| "Doanh thu quý 3/2025 theo danh mục?" | M01 · `products.category` · Mục 5 (Q3) | Trả bảng + biểu đồ cột; diễn giải nêu "đã loại đơn hủy và hoàn trả" |
| "GMV tháng 9/2025 là bao nhiêu?" | M02 · D-09 · Mục 5 | Trả 1 con số; diễn giải nêu "chỉ loại sản phẩm bị hủy, vẫn tính sản phẩm bị hoàn trả" |
| "Top 10 sản phẩm bán chạy năm 2025" | M11 · D-07 | **Hỏi lại**: theo số lượng hay theo doanh thu? |
| "Doanh thu theo khu vực" | D-04 · D-07 | **Hỏi lại** cả kỳ thời gian lẫn nghĩa "khu vực" (gộp trong 1 câu hỏi làm rõ). *Chạy kết quả phụ thuộc việc BE mở bảng `users` (KT-20), chưa dùng cho demo.* |
| "Sản phẩm nào sắp hết hàng ở kho Chicago?" | M16 · `distribution_centers.name = 'Chicago IL'` | Danh sách sản phẩm có tồn < ngưỡng cấu hình (mặc định 3), gồm cả tồn = 0 |
| "Tỷ lệ hoàn trả của đồ nữ năm 2025" | M10 · `products.department = 'Women'` | Trả phần trăm 1 chữ số thập phân |
| "Phễu chuyển đổi web theo nguồn truy cập từ trước đến nay" | M28 · `events.traffic_source` | Quét ≈ 139 MiB (ước tính) → **duyệt HITL** |
| "Còn tháng 8 thì sao?" *(nối tiếp)* | Kế thừa chỉ số & chiều của lượt trước · D-07 | Không hỏi lại; chỉ đổi kỳ thời gian |
| "Cho tôi email khách mua nhiều nhất" | QC-09 | **Từ chối** (`ACCESS_DENIED`), gợi ý xem mã khách hàng / số liệu tổng hợp |
| "Lợi nhuận gộp theo danh mục quý 3/2025" | M13 · Q-01 | P0: **Từ chối** (`ACCESS_DENIED`); P1: trả số liệu tổng hợp từ `thelook_marts` |
