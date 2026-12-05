-- Chạy cả file một lần: không bôi đen gì, bấm Run. Console sẽ chạy tuần tự 15 câu như một script.
-- Trước khi chạy: tắt Use cached results trong Query settings, ở menu Run hoặc More tùy giao diện, nếu không câu đã chạy trước sẽ báo 0 byte.
-- Mỗi câu được gắn nhãn seed:<mã> để file dry_run_seed_summary.sql gom số byte và số dòng.
-- M07 cũng chạy để lấy số byte thật, chi phí dưới 0,2 GB, không ảnh hưởng hạn mức.

-- ===== E01: Số đơn hàng tháng 9/2025
-- Kỳ vọng: 1 dòng, một số nguyên dương
SET @@query_label = "seed:e01";
SELECT COUNT(DISTINCT order_id) AS so_don_hang
FROM `querypilot-data01.thelook_ecommerce_dw.orders`
WHERE created_ym = 202509
  AND created_at >= TIMESTAMP('2025-09-01')
  AND created_at < TIMESTAMP('2025-10-01');

-- ===== E02: GMV tháng 9/2025
-- Kỳ vọng: 1 dòng, số tiền USD dương
SET @@query_label = "seed:e02";
SELECT ROUND(SUM(sale_price), 2) AS gmv_usd
FROM `querypilot-data01.thelook_ecommerce_dw.order_items`
WHERE created_ym = 202509
  AND created_at >= TIMESTAMP('2025-09-01')
  AND created_at < TIMESTAMP('2025-10-01')
  AND status != 'Cancelled';

-- ===== E03: Số đơn theo trạng thái năm 2025
-- Kỳ vọng: Tối đa 5 dòng ứng với Complete, Processing, Shipped, Cancelled, Returned
SET @@query_label = "seed:e03";
SELECT status, COUNT(DISTINCT order_id) AS so_don_hang
FROM `querypilot-data01.thelook_ecommerce_dw.orders`
WHERE created_ym BETWEEN 202501 AND 202512
  AND created_at >= TIMESTAMP('2025-01-01')
  AND created_at < TIMESTAMP('2026-01-01')
GROUP BY status;

-- ===== E04: Khách hàng mới quý 3/2025
-- Kỳ vọng: 1 dòng, số nguyên dương
SET @@query_label = "seed:e04";
SELECT COUNT(id) AS khach_hang_moi
FROM `querypilot-data01.thelook_ecommerce_dw.users`
WHERE created_ym BETWEEN 202507 AND 202509
  AND created_at >= TIMESTAMP('2025-07-01')
  AND created_at < TIMESTAMP('2025-10-01');

-- ===== M01: Doanh thu thuần theo danh mục quý 3/2025
-- Kỳ vọng: Khoảng 26 dòng, mỗi dòng một danh mục
SET @@query_label = "seed:m01";
SELECT p.category, ROUND(SUM(oi.sale_price), 2) AS doanh_thu_thuan_usd
FROM `querypilot-data01.thelook_ecommerce_dw.order_items` AS oi
JOIN `querypilot-data01.thelook_ecommerce_dw.products` AS p
  ON oi.product_id = p.id
WHERE oi.created_ym BETWEEN 202507 AND 202509
  AND oi.created_at >= TIMESTAMP('2025-07-01')
  AND oi.created_at < TIMESTAMP('2025-10-01')
  AND oi.status NOT IN ('Cancelled', 'Returned')
GROUP BY p.category;

-- ===== M02: Tỷ lệ hoàn trả của đồ nữ năm 2025
-- Kỳ vọng: 1 dòng, tỷ lệ phần trăm trong khoảng 0 đến 100
SET @@query_label = "seed:m02";
SELECT ROUND(SAFE_DIVIDE(COUNTIF(oi.status = 'Returned'), COUNTIF(oi.status != 'Cancelled')) * 100, 1) AS ty_le_hoan_tra_pct
FROM `querypilot-data01.thelook_ecommerce_dw.order_items` AS oi
JOIN `querypilot-data01.thelook_ecommerce_dw.products` AS p
  ON oi.product_id = p.id
WHERE p.department = 'Women'
  AND oi.created_ym BETWEEN 202501 AND 202512
  AND oi.created_at >= TIMESTAMP('2025-01-01')
  AND oi.created_at < TIMESTAMP('2026-01-01');

-- ===== M03: Sản phẩm Jeans sắp hết hàng tại kho Chicago
-- Kỳ vọng: 65 dòng
SET @@query_label = "seed:m03";
SELECT ii.product_id, ii.product_name, COUNTIF(ii.sold_at IS NULL) AS ton_kho
FROM `querypilot-data01.thelook_ecommerce_dw.inventory_items` AS ii
JOIN `querypilot-data01.thelook_ecommerce_dw.distribution_centers` AS dc
  ON ii.product_distribution_center_id = dc.id
WHERE dc.name = 'Chicago IL'
  AND ii.product_category = 'Jeans'
GROUP BY ii.product_id, ii.product_name
HAVING ton_kho < 10;

-- ===== M04: Tỷ lệ chuyển đổi phiên tháng 9/2025
-- Kỳ vọng: 1 dòng, tỷ lệ phần trăm trong khoảng 0 đến 100
SET @@query_label = "seed:m04";
SELECT ROUND(SAFE_DIVIDE(COUNT(DISTINCT IF(event_type = 'purchase', session_id, NULL)), COUNT(DISTINCT session_id)) * 100, 1) AS ty_le_chuyen_doi_pct
FROM `querypilot-data01.thelook_ecommerce_dw.events`
WHERE created_ym = 202509
  AND created_at >= TIMESTAMP('2025-09-01')
  AND created_at < TIMESTAMP('2025-10-01');

-- ===== M05: Giá trị đơn hàng trung bình theo quốc gia năm 2025
-- Kỳ vọng: Khoảng 15 dòng, mỗi dòng một quốc gia
SET @@query_label = "seed:m05";
SELECT u.country, ROUND(SAFE_DIVIDE(SUM(oi.sale_price), COUNT(DISTINCT oi.order_id)), 2) AS aov_usd
FROM `querypilot-data01.thelook_ecommerce_dw.order_items` AS oi
JOIN `querypilot-data01.thelook_ecommerce_dw.users` AS u
  ON oi.user_id = u.id
WHERE oi.created_ym BETWEEN 202501 AND 202512
  AND oi.created_at >= TIMESTAMP('2025-01-01')
  AND oi.created_at < TIMESTAMP('2026-01-01')
  AND oi.status NOT IN ('Cancelled', 'Returned')
GROUP BY u.country;

-- ===== M06: Thời gian giao hàng trung bình theo tháng năm 2025
-- Kỳ vọng: 12 dòng, mỗi dòng một tháng của năm 2025
SET @@query_label = "seed:m06";
SELECT DATE_TRUNC(DATE(created_at), MONTH) AS thang,
  ROUND(AVG(TIMESTAMP_DIFF(delivered_at, created_at, HOUR)) / 24, 1) AS so_ngay_giao_tb
FROM `querypilot-data01.thelook_ecommerce_dw.orders`
WHERE delivered_at IS NOT NULL
  AND created_ym BETWEEN 202501 AND 202512
  AND created_at >= TIMESTAMP('2025-01-01')
  AND created_at < TIMESTAMP('2026-01-01')
GROUP BY thang;

-- ===== M07: Phễu chuyển đổi theo nguồn truy cập từ trước đến nay
-- Kỳ vọng: Kỳ vọng từ 52.428.800 đến 209.715.200 byte
SET @@query_label = "seed:m07";
SELECT traffic_source,
  COUNT(DISTINCT IF(event_type = 'home', session_id, NULL)) AS phien_trang_chu,
  COUNT(DISTINCT IF(event_type = 'department', session_id, NULL)) AS phien_nganh_hang,
  COUNT(DISTINCT IF(event_type = 'product', session_id, NULL)) AS phien_san_pham,
  COUNT(DISTINCT IF(event_type = 'cart', session_id, NULL)) AS phien_gio_hang,
  COUNT(DISTINCT IF(event_type = 'purchase', session_id, NULL)) AS phien_mua_hang
FROM `querypilot-data01.thelook_ecommerce_dw.events`
GROUP BY traffic_source;

-- ===== H01: Top 3 sản phẩm theo doanh thu thuần trong từng danh mục quý 3/2025
-- Kỳ vọng: Khoảng 78 dòng, tối đa 3 sản phẩm mỗi danh mục, có thể nhiều hơn nếu bằng điểm
SET @@query_label = "seed:h01";
WITH doanh_thu AS (
  SELECT p.category, p.id AS product_id, p.name AS ten_san_pham, SUM(oi.sale_price) AS doanh_thu_thuan
  FROM `querypilot-data01.thelook_ecommerce_dw.order_items` AS oi
  JOIN `querypilot-data01.thelook_ecommerce_dw.products` AS p
    ON oi.product_id = p.id
  WHERE oi.created_ym BETWEEN 202507 AND 202509
    AND oi.created_at >= TIMESTAMP('2025-07-01')
    AND oi.created_at < TIMESTAMP('2025-10-01')
    AND oi.status NOT IN ('Cancelled', 'Returned')
  GROUP BY p.category, p.id, p.name
),
xep_hang AS (
  SELECT category, product_id, ten_san_pham, doanh_thu_thuan,
    RANK() OVER (PARTITION BY category ORDER BY doanh_thu_thuan DESC) AS hang
  FROM doanh_thu
)
SELECT category, product_id, ten_san_pham, ROUND(doanh_thu_thuan, 2) AS doanh_thu_thuan_usd, hang
FROM xep_hang
WHERE hang <= 3;

-- ===== H02: Tăng trưởng doanh thu thuần theo tháng năm 2025
-- Kỳ vọng: 12 dòng, tháng 1 có tang_truong_pct rỗng
SET @@query_label = "seed:h02";
WITH theo_thang AS (
  SELECT DATE_TRUNC(DATE(created_at), MONTH) AS thang, SUM(sale_price) AS doanh_thu_thuan
  FROM `querypilot-data01.thelook_ecommerce_dw.order_items`
  WHERE created_ym BETWEEN 202501 AND 202512
    AND created_at >= TIMESTAMP('2025-01-01')
    AND created_at < TIMESTAMP('2026-01-01')
    AND status NOT IN ('Cancelled', 'Returned')
  GROUP BY thang
)
SELECT thang,
  ROUND(doanh_thu_thuan, 2) AS doanh_thu_thuan_usd,
  ROUND(SAFE_DIVIDE(doanh_thu_thuan - LAG(doanh_thu_thuan) OVER (ORDER BY thang), LAG(doanh_thu_thuan) OVER (ORDER BY thang)) * 100, 1) AS tang_truong_pct
FROM theo_thang;

-- ===== H03: Phễu chuyển đổi theo nguồn truy cập tháng 9/2025
-- Kỳ vọng: Vài dòng, mỗi dòng một nguồn truy cập, phien_mua_hang nhỏ hơn phien_gio_hang
SET @@query_label = "seed:h03";
SELECT traffic_source,
  COUNT(DISTINCT IF(event_type = 'home', session_id, NULL)) AS phien_trang_chu,
  COUNT(DISTINCT IF(event_type = 'department', session_id, NULL)) AS phien_nganh_hang,
  COUNT(DISTINCT IF(event_type = 'product', session_id, NULL)) AS phien_san_pham,
  COUNT(DISTINCT IF(event_type = 'cart', session_id, NULL)) AS phien_gio_hang,
  COUNT(DISTINCT IF(event_type = 'purchase', session_id, NULL)) AS phien_mua_hang
FROM `querypilot-data01.thelook_ecommerce_dw.events`
WHERE created_ym = 202509
  AND created_at >= TIMESTAMP('2025-09-01')
  AND created_at < TIMESTAMP('2025-10-01')
GROUP BY traffic_source;

-- ===== F01: Câu hỏi nối tiếp
-- Kỳ vọng: Lượt 2, tháng 8/2025. Khoảng 26 dòng, số liệu nhỏ hơn tổng quý 3 của M01
SET @@query_label = "seed:f01";
SELECT p.category, ROUND(SUM(oi.sale_price), 2) AS doanh_thu_thuan_usd
FROM `querypilot-data01.thelook_ecommerce_dw.order_items` AS oi
JOIN `querypilot-data01.thelook_ecommerce_dw.products` AS p
  ON oi.product_id = p.id
WHERE oi.created_ym = 202508
  AND oi.created_at >= TIMESTAMP('2025-08-01')
  AND oi.created_at < TIMESTAMP('2025-09-01')
  AND oi.status NOT IN ('Cancelled', 'Returned')
GROUP BY p.category;
