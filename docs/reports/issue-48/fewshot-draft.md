# Bản nháp ví dụ few-shot cho #48

Ngày 11/12/2026. Bản nháp gồm 13 ví dụ cho 6 dạng truy vấn mà cấu hình C còn trả lời sai trong thí nghiệm rag-ablation. Các ví dụ chưa được nạp vào `seeds/few_shot_examples.json` và chưa nhúng lên Supabase.

## Trạng thái kiểm tra

- Câu hỏi là bản nháp, cần Mai sửa lại theo cách người dùng thật hỏi.
- Công thức theo `docs/business_glossary.md`, cần Hân rà trước khi nạp.
- Mọi SQL đã qua bộ kiểm tra chỉ đọc của `sql_policy`, khớp danh sách bảng khai báo, đã dry-run và chạy thật một lần trên BigQuery Sandbox. Số byte quét của mỗi câu đều dưới ngưỡng 50 MiB mà test yêu cầu.
- Mức gần nhất với câu đánh giá được đo bằng độ giống chuỗi, để phát hiện câu viết gần như y hệt. Không câu nào vượt 0.78. Hai câu ban đầu gần M15 và H07 đã được thay.

## Tổng hợp

| Mã | Dạng | Câu hỏi nháp | Chỉ số | Byte quét | Số dòng | Câu đánh giá gần nhất |
|---|---|---|---|---:|---:|---|
| FS29 | Top N trong từng nhóm | Ở mỗi quốc gia, danh mục nào bán được nhiều sản phẩm nhất trong quý 1/2025? | M06 M11 | 2791307 | 24 | H07 0.63 |
| FS30 | Top N trong từng nhóm | Mỗi tháng trong quý 4/2024, hai thương hiệu nào mang về doanh thu cao nhất? | M01 M11 | 906825 | 6 | M10 0.44 |
| FS31 | So với kỳ trước | Số khách đăng ký mới mỗi quý năm 2024 thay đổi bao nhiêu phần trăm so với quý trước đó? | M23 | 295248 | 4 | H02 0.65 |
| FS32 | So với kỳ trước | Lượt truy cập web từng tháng trong 6 tháng đầu năm 2025 chênh lệch bao nhiêu so với tháng liền trước? | M26 | 10370268 | 6 | H02 0.61 |
| FS33 | Tỷ lệ trên bảng events | Tỷ lệ chuyển đổi phiên của từng tháng trong quý 1/2025? | M27 | 5821343 | 3 | M04 0.77 |
| FS34 | Tỷ lệ trên bảng events | Tỷ lệ bỏ giỏ hàng của từng trình duyệt trong tháng 5/2025? | M29 | 2403671 | 5 | H04 0.67 |
| FS35 | Tỷ lệ trên bảng events | Trong quý 2/2025, bao nhiêu phần trăm phiên đã xem sản phẩm có thêm hàng vào giỏ, chia theo nguồn truy cập? | M28 | 7076707 | 5 | E15 0.52 |
| FS36 | Nhóm tuổi | Doanh thu năm 2024 đến từ mỗi nhóm tuổi khách hàng là bao nhiêu? | M01 | 2725197 | 6 | M13 0.63 |
| FS37 | Nhóm tuổi | Mỗi khách thuộc từng nhóm tuổi chi tiêu trung bình bao nhiêu trong năm 2024? | M25 | 2725197 | 6 | E03 0.53 |
| FS38 | Lọc sau khi gom nhóm | Những danh mục nào đạt doanh thu trên 50 nghìn USD trong năm 2024? | M01 | 1719358 | 10 | H09 0.68 |
| FS39 | Lọc sau khi gom nhóm | Quốc gia nào có tỷ lệ hủy đơn vượt 15% trong năm 2024? | M09 | 2569414 | 3 | H09 0.64 |
| FS40 | Xếp hạng theo quốc gia | Năm 2024, năm quốc gia nào có nhiều khách mua hàng nhất? | M24 M11 | 2705561 | 5 | H08 0.69 |
| FS41 | Xếp hạng theo quốc gia | Xếp hạng các quốc gia theo tỷ lệ trả hàng trong năm 2024, quốc gia trả nhiều nhất đứng đầu? | M10 | 2705561 | 14 | M09 0.47 |

## Điểm cần Hân và Mai lưu ý

- FS29 có nhiều quốc gia ít đơn nên xuất hiện đồng hạng, kết quả 24 dòng. Cần chốt có giữ đồng hạng hay chỉ lấy một danh mục mỗi quốc gia.
- FS39 dùng ngưỡng 15% và FS38 dùng ngưỡng 50 nghìn USD, chọn để kết quả có vài dòng. Có thể đổi ngưỡng nếu nghiệp vụ có mốc chuẩn.
- FS41 xếp hạng theo tỷ lệ chưa làm tròn nên hai quốc gia cùng hiển thị 13.5% vẫn có hạng khác nhau.
- Nhóm tuổi theo mục 4.6 của business glossary, kết quả có đủ 6 nhóm. Câu SQL sắp theo chuỗi nên nhóm "Dưới 18" đứng cuối bảng.
- E02 về GMV chưa có ví dụ mới vì cần chốt định nghĩa GMV trước.

## SQL từng ví dụ

### FS29. Ở mỗi quốc gia, danh mục nào bán được nhiều sản phẩm nhất trong quý 1/2025?

Dạng: Top N trong từng nhóm. Mức khó: hard. Bảng: order_items, products, users.

```sql
WITH theo_quoc_gia AS (
  SELECT u.country, p.category, COUNT(oi.id) AS so_san_pham_ban_ra
  FROM `querypilot-data01.thelook_ecommerce_dw.order_items` AS oi
  JOIN `querypilot-data01.thelook_ecommerce_dw.products` AS p
    ON oi.product_id = p.id
  JOIN `querypilot-data01.thelook_ecommerce_dw.users` AS u
    ON oi.user_id = u.id
  WHERE oi.created_ym BETWEEN 202501 AND 202503
    AND oi.created_at >= TIMESTAMP('2025-01-01')
    AND oi.created_at < TIMESTAMP('2025-04-01')
    AND oi.status NOT IN ('Cancelled', 'Returned')
  GROUP BY u.country, p.category
)
SELECT country, category, so_san_pham_ban_ra
FROM (
  SELECT country, category, so_san_pham_ban_ra,
    RANK() OVER (PARTITION BY country ORDER BY so_san_pham_ban_ra DESC) AS hang
  FROM theo_quoc_gia
)
WHERE hang = 1
```

### FS30. Mỗi tháng trong quý 4/2024, hai thương hiệu nào mang về doanh thu cao nhất?

Dạng: Top N trong từng nhóm. Mức khó: hard. Bảng: order_items, products.

```sql
WITH theo_thang AS (
  SELECT oi.created_ym AS thang, p.brand, SUM(oi.sale_price) AS doanh_thu_thuan
  FROM `querypilot-data01.thelook_ecommerce_dw.order_items` AS oi
  JOIN `querypilot-data01.thelook_ecommerce_dw.products` AS p
    ON oi.product_id = p.id
  WHERE oi.created_ym BETWEEN 202410 AND 202412
    AND oi.created_at >= TIMESTAMP('2024-10-01')
    AND oi.created_at < TIMESTAMP('2025-01-01')
    AND oi.status NOT IN ('Cancelled', 'Returned')
  GROUP BY thang, p.brand
)
SELECT thang, brand, ROUND(doanh_thu_thuan, 2) AS doanh_thu_thuan_usd
FROM (
  SELECT thang, brand, doanh_thu_thuan,
    RANK() OVER (PARTITION BY thang ORDER BY doanh_thu_thuan DESC) AS hang
  FROM theo_thang
)
WHERE hang <= 2
```

### FS31. Số khách đăng ký mới mỗi quý năm 2024 thay đổi bao nhiêu phần trăm so với quý trước đó?

Dạng: So với kỳ trước. Mức khó: hard. Bảng: users.

```sql
WITH theo_quy AS (
  SELECT EXTRACT(QUARTER FROM created_at) AS quy, COUNT(id) AS khach_hang_moi
  FROM `querypilot-data01.thelook_ecommerce_dw.users`
  WHERE created_ym BETWEEN 202401 AND 202412
    AND created_at >= TIMESTAMP('2024-01-01')
    AND created_at < TIMESTAMP('2025-01-01')
  GROUP BY quy
)
SELECT quy, khach_hang_moi,
  LAG(khach_hang_moi) OVER (ORDER BY quy) AS khach_hang_moi_quy_truoc,
  ROUND(SAFE_DIVIDE(khach_hang_moi - LAG(khach_hang_moi) OVER (ORDER BY quy),
    LAG(khach_hang_moi) OVER (ORDER BY quy)) * 100, 1) AS thay_doi_pct
FROM theo_quy
ORDER BY quy
```

### FS32. Lượt truy cập web từng tháng trong 6 tháng đầu năm 2025 chênh lệch bao nhiêu so với tháng liền trước?

Dạng: So với kỳ trước. Mức khó: hard. Bảng: events.

```sql
WITH theo_thang AS (
  SELECT created_ym AS thang, COUNT(DISTINCT session_id) AS so_phien
  FROM `querypilot-data01.thelook_ecommerce_dw.events`
  WHERE created_ym BETWEEN 202501 AND 202506
    AND created_at >= TIMESTAMP('2025-01-01')
    AND created_at < TIMESTAMP('2025-07-01')
  GROUP BY thang
)
SELECT thang, so_phien,
  so_phien - LAG(so_phien) OVER (ORDER BY thang) AS chenh_lech_so_phien,
  ROUND(SAFE_DIVIDE(so_phien - LAG(so_phien) OVER (ORDER BY thang),
    LAG(so_phien) OVER (ORDER BY thang)) * 100, 1) AS thay_doi_pct
FROM theo_thang
ORDER BY thang
```

### FS33. Tỷ lệ chuyển đổi phiên của từng tháng trong quý 1/2025?

Dạng: Tỷ lệ trên bảng events. Mức khó: medium. Bảng: events.

```sql
SELECT created_ym AS thang,
  ROUND(SAFE_DIVIDE(COUNT(DISTINCT IF(event_type = 'purchase', session_id, NULL)), COUNT(DISTINCT session_id)) * 100, 1) AS ty_le_chuyen_doi_pct
FROM `querypilot-data01.thelook_ecommerce_dw.events`
WHERE created_ym BETWEEN 202501 AND 202503
  AND created_at >= TIMESTAMP('2025-01-01')
  AND created_at < TIMESTAMP('2025-04-01')
GROUP BY thang
ORDER BY thang
```

### FS34. Tỷ lệ bỏ giỏ hàng của từng trình duyệt trong tháng 5/2025?

Dạng: Tỷ lệ trên bảng events. Mức khó: medium. Bảng: events.

```sql
SELECT browser,
  ROUND(SAFE_DIVIDE(
    COUNT(DISTINCT IF(event_type = 'cart', session_id, NULL)) - COUNT(DISTINCT IF(event_type = 'purchase', session_id, NULL)),
    COUNT(DISTINCT IF(event_type = 'cart', session_id, NULL))) * 100, 1) AS ty_le_bo_gio_pct
FROM `querypilot-data01.thelook_ecommerce_dw.events`
WHERE created_ym = 202505
  AND created_at >= TIMESTAMP('2025-05-01')
  AND created_at < TIMESTAMP('2025-06-01')
GROUP BY browser
```

### FS35. Trong quý 2/2025, bao nhiêu phần trăm phiên đã xem sản phẩm có thêm hàng vào giỏ, chia theo nguồn truy cập?

Dạng: Tỷ lệ trên bảng events. Mức khó: hard. Bảng: events.

```sql
SELECT traffic_source,
  COUNT(DISTINCT IF(event_type = 'product', session_id, NULL)) AS phien_xem_san_pham,
  COUNT(DISTINCT IF(event_type = 'cart', session_id, NULL)) AS phien_them_gio,
  ROUND(SAFE_DIVIDE(COUNT(DISTINCT IF(event_type = 'cart', session_id, NULL)),
    COUNT(DISTINCT IF(event_type = 'product', session_id, NULL))) * 100, 1) AS ty_le_xem_sang_gio_pct
FROM `querypilot-data01.thelook_ecommerce_dw.events`
WHERE created_ym BETWEEN 202504 AND 202506
  AND created_at >= TIMESTAMP('2025-04-01')
  AND created_at < TIMESTAMP('2025-07-01')
GROUP BY traffic_source
```

### FS36. Doanh thu năm 2024 đến từ mỗi nhóm tuổi khách hàng là bao nhiêu?

Dạng: Nhóm tuổi. Mức khó: medium. Bảng: order_items, users.

```sql
SELECT
  CASE
      WHEN u.age < 18 THEN 'Dưới 18'
      WHEN u.age BETWEEN 18 AND 24 THEN '18-24'
      WHEN u.age BETWEEN 25 AND 34 THEN '25-34'
      WHEN u.age BETWEEN 35 AND 44 THEN '35-44'
      WHEN u.age BETWEEN 45 AND 54 THEN '45-54'
      ELSE '55 trở lên'
    END AS nhom_tuoi,
  ROUND(SUM(oi.sale_price), 2) AS doanh_thu_thuan_usd
FROM `querypilot-data01.thelook_ecommerce_dw.order_items` AS oi
JOIN `querypilot-data01.thelook_ecommerce_dw.users` AS u
  ON oi.user_id = u.id
WHERE oi.created_ym BETWEEN 202401 AND 202412
  AND oi.created_at >= TIMESTAMP('2024-01-01')
  AND oi.created_at < TIMESTAMP('2025-01-01')
  AND oi.status NOT IN ('Cancelled', 'Returned')
GROUP BY nhom_tuoi
ORDER BY nhom_tuoi
```

### FS37. Mỗi khách thuộc từng nhóm tuổi chi tiêu trung bình bao nhiêu trong năm 2024?

Dạng: Nhóm tuổi. Mức khó: medium. Bảng: order_items, users.

```sql
SELECT
  CASE
      WHEN u.age < 18 THEN 'Dưới 18'
      WHEN u.age BETWEEN 18 AND 24 THEN '18-24'
      WHEN u.age BETWEEN 25 AND 34 THEN '25-34'
      WHEN u.age BETWEEN 35 AND 44 THEN '35-44'
      WHEN u.age BETWEEN 45 AND 54 THEN '45-54'
      ELSE '55 trở lên'
    END AS nhom_tuoi,
  ROUND(SAFE_DIVIDE(SUM(oi.sale_price), COUNT(DISTINCT oi.user_id)), 2) AS doanh_thu_moi_khach_usd
FROM `querypilot-data01.thelook_ecommerce_dw.order_items` AS oi
JOIN `querypilot-data01.thelook_ecommerce_dw.users` AS u
  ON oi.user_id = u.id
WHERE oi.created_ym BETWEEN 202401 AND 202412
  AND oi.created_at >= TIMESTAMP('2024-01-01')
  AND oi.created_at < TIMESTAMP('2025-01-01')
  AND oi.status NOT IN ('Cancelled', 'Returned')
GROUP BY nhom_tuoi
ORDER BY nhom_tuoi
```

### FS38. Những danh mục nào đạt doanh thu trên 50 nghìn USD trong năm 2024?

Dạng: Lọc sau khi gom nhóm. Mức khó: medium. Bảng: order_items, products.

```sql
SELECT p.category, ROUND(SUM(oi.sale_price), 2) AS doanh_thu_thuan_usd
FROM `querypilot-data01.thelook_ecommerce_dw.order_items` AS oi
JOIN `querypilot-data01.thelook_ecommerce_dw.products` AS p
  ON oi.product_id = p.id
WHERE oi.created_ym BETWEEN 202401 AND 202412
  AND oi.created_at >= TIMESTAMP('2024-01-01')
  AND oi.created_at < TIMESTAMP('2025-01-01')
  AND oi.status NOT IN ('Cancelled', 'Returned')
GROUP BY p.category
HAVING SUM(oi.sale_price) > 50000
ORDER BY doanh_thu_thuan_usd DESC
```

### FS39. Quốc gia nào có tỷ lệ hủy đơn vượt 15% trong năm 2024?

Dạng: Lọc sau khi gom nhóm. Mức khó: hard. Bảng: orders, users.

```sql
SELECT u.country,
  ROUND(SAFE_DIVIDE(COUNT(DISTINCT IF(o.status = 'Cancelled', o.order_id, NULL)), COUNT(DISTINCT o.order_id)) * 100, 1) AS ty_le_huy_pct
FROM `querypilot-data01.thelook_ecommerce_dw.orders` AS o
JOIN `querypilot-data01.thelook_ecommerce_dw.users` AS u
  ON o.user_id = u.id
WHERE o.created_ym BETWEEN 202401 AND 202412
  AND o.created_at >= TIMESTAMP('2024-01-01')
  AND o.created_at < TIMESTAMP('2025-01-01')
GROUP BY u.country
HAVING SAFE_DIVIDE(COUNT(DISTINCT IF(o.status = 'Cancelled', o.order_id, NULL)), COUNT(DISTINCT o.order_id)) > 0.15
ORDER BY ty_le_huy_pct DESC
```

### FS40. Năm 2024, năm quốc gia nào có nhiều khách mua hàng nhất?

Dạng: Xếp hạng theo quốc gia. Mức khó: medium. Bảng: order_items, users.

```sql
SELECT u.country, COUNT(DISTINCT oi.user_id) AS so_khach_mua_hang
FROM `querypilot-data01.thelook_ecommerce_dw.order_items` AS oi
JOIN `querypilot-data01.thelook_ecommerce_dw.users` AS u
  ON oi.user_id = u.id
WHERE oi.created_ym BETWEEN 202401 AND 202412
  AND oi.created_at >= TIMESTAMP('2024-01-01')
  AND oi.created_at < TIMESTAMP('2025-01-01')
  AND oi.status NOT IN ('Cancelled', 'Returned')
GROUP BY u.country
ORDER BY so_khach_mua_hang DESC
LIMIT 5
```

### FS41. Xếp hạng các quốc gia theo tỷ lệ trả hàng trong năm 2024, quốc gia trả nhiều nhất đứng đầu?

Dạng: Xếp hạng theo quốc gia. Mức khó: hard. Bảng: order_items, users.

```sql
SELECT u.country,
  ROUND(SAFE_DIVIDE(COUNTIF(oi.status = 'Returned'), COUNTIF(oi.status != 'Cancelled')) * 100, 1) AS ty_le_hoan_tra_pct,
  RANK() OVER (ORDER BY SAFE_DIVIDE(COUNTIF(oi.status = 'Returned'), COUNTIF(oi.status != 'Cancelled')) DESC) AS hang
FROM `querypilot-data01.thelook_ecommerce_dw.order_items` AS oi
JOIN `querypilot-data01.thelook_ecommerce_dw.users` AS u
  ON oi.user_id = u.id
WHERE oi.created_ym BETWEEN 202401 AND 202412
  AND oi.created_at >= TIMESTAMP('2024-01-01')
  AND oi.created_at < TIMESTAMP('2025-01-01')
GROUP BY u.country
ORDER BY hang
```
