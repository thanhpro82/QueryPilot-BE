-- =============================================================================
-- Kịch bản khởi tạo kho dữ liệu phân tích cho dự án QueryPilot
-- Dự án Google Cloud: querypilot-data01
-- Kho dữ liệu đích: thelook_ecommerce_dw tại vùng lưu trữ US
-- Phụ trách: Vũ Thị Ngọc Mai, Issue #1
--
-- Ghi chú thiết kế phân vùng:
--   Trên môi trường BigQuery Sandbox miễn phí, cấu hình phân vùng theo kiểu DATE
--   bị tự động xóa các phân vùng cũ hơn 60 ngày. Kịch bản này tạo cột số nguyên
--   created_ym theo định dạng YYYYMM kết hợp PARTITION BY RANGE_BUCKET và
--   CLUSTER BY nhằm bảo toàn trọn vẹn hơn 3,2 triệu bản ghi lịch sử giai đoạn
--   2019-2026 đồng thời đảm bảo cơ chế cắt tỉa phân vùng khi ước tính dry-run.
-- =============================================================================

-- -----------------------------------------------------------------------------
-- Phần 1: Khởi tạo kho dữ liệu đích tại vùng US
-- -----------------------------------------------------------------------------
CREATE SCHEMA IF NOT EXISTS `thelook_ecommerce_dw`
OPTIONS (
  location = 'US',
  description = 'Kho dữ liệu phân tích TheLook E-Commerce cho hệ thống QueryPilot'
);

-- -----------------------------------------------------------------------------
-- Phần 2: Sao chép bảy bảng dữ liệu kèm cấu hình phân vùng và gom cụm
-- -----------------------------------------------------------------------------

-- 2.1. Bảng trung tâm phân phối gồm 10 bản ghi
CREATE TABLE IF NOT EXISTS `thelook_ecommerce_dw.distribution_centers` AS
SELECT
  id,
  name,
  latitude,
  longitude
FROM `bigquery-public-data.thelook_ecommerce.distribution_centers`;

-- 2.2. Bảng danh mục sản phẩm khoảng 29.120 bản ghi
CREATE TABLE IF NOT EXISTS `thelook_ecommerce_dw.products`
CLUSTER BY department, category, brand AS
SELECT
  id,
  cost,
  category,
  name,
  brand,
  retail_price,
  department,
  sku,
  distribution_center_id
FROM `bigquery-public-data.thelook_ecommerce.products`;

-- 2.3. Bảng hồ sơ khách hàng khoảng 100.000 bản ghi
CREATE TABLE IF NOT EXISTS `thelook_ecommerce_dw.users`
PARTITION BY RANGE_BUCKET(created_ym, GENERATE_ARRAY(201901, 202801, 1))
CLUSTER BY country, state, traffic_source AS
SELECT
  id,
  first_name,
  last_name,
  email,
  age,
  gender,
  state,
  street_address,
  postal_code,
  city,
  country,
  latitude,
  longitude,
  traffic_source,
  created_at,
  EXTRACT(YEAR FROM created_at) * 100 + EXTRACT(MONTH FROM created_at) AS created_ym
FROM `bigquery-public-data.thelook_ecommerce.users`;

-- 2.4. Bảng đơn hàng khoảng 125.000 bản ghi
CREATE TABLE IF NOT EXISTS `thelook_ecommerce_dw.orders`
PARTITION BY RANGE_BUCKET(created_ym, GENERATE_ARRAY(201901, 202801, 1))
CLUSTER BY status, user_id AS
SELECT
  order_id,
  user_id,
  status,
  gender,
  created_at,
  EXTRACT(YEAR FROM created_at) * 100 + EXTRACT(MONTH FROM created_at) AS created_ym,
  returned_at,
  shipped_at,
  delivered_at,
  num_of_item
FROM `bigquery-public-data.thelook_ecommerce.orders`;

-- 2.5. Bảng chi tiết đơn hàng khoảng 181.000 bản ghi
CREATE TABLE IF NOT EXISTS `thelook_ecommerce_dw.order_items`
PARTITION BY RANGE_BUCKET(created_ym, GENERATE_ARRAY(201901, 202801, 1))
CLUSTER BY status, product_id, user_id AS
SELECT
  id,
  order_id,
  user_id,
  product_id,
  inventory_item_id,
  status,
  created_at,
  EXTRACT(YEAR FROM created_at) * 100 + EXTRACT(MONTH FROM created_at) AS created_ym,
  shipped_at,
  delivered_at,
  returned_at,
  sale_price
FROM `bigquery-public-data.thelook_ecommerce.order_items`;

-- 2.6. Bảng hàng tồn kho vật lý khoảng 490.000 bản ghi
CREATE TABLE IF NOT EXISTS `thelook_ecommerce_dw.inventory_items`
PARTITION BY RANGE_BUCKET(created_ym, GENERATE_ARRAY(201901, 202801, 1))
CLUSTER BY product_distribution_center_id, product_category, sold_at AS
SELECT
  id,
  product_id,
  created_at,
  EXTRACT(YEAR FROM created_at) * 100 + EXTRACT(MONTH FROM created_at) AS created_ym,
  sold_at,
  cost,
  product_category,
  product_name,
  product_brand,
  product_retail_price,
  product_department,
  product_sku,
  product_distribution_center_id
FROM `bigquery-public-data.thelook_ecommerce.inventory_items`;

-- 2.7. Bảng nhật ký hành vi web hơn 2.430.000 bản ghi
CREATE TABLE IF NOT EXISTS `thelook_ecommerce_dw.events`
PARTITION BY RANGE_BUCKET(created_ym, GENERATE_ARRAY(201901, 202801, 1))
CLUSTER BY event_type, traffic_source, user_id AS
SELECT
  id,
  user_id,
  sequence_number,
  session_id,
  created_at,
  EXTRACT(YEAR FROM created_at) * 100 + EXTRACT(MONTH FROM created_at) AS created_ym,
  ip_address,
  city,
  state,
  postal_code,
  browser,
  traffic_source,
  uri,
  event_type
FROM `bigquery-public-data.thelook_ecommerce.events`;

-- -----------------------------------------------------------------------------
-- Phần 3: Kiểm tra số lượng bản ghi và dung lượng từng bảng sau khi khởi tạo
-- -----------------------------------------------------------------------------
SELECT
  table_id AS table_name,
  row_count,
  ROUND(size_bytes / (1024 * 1024), 2) AS size_mb
FROM `thelook_ecommerce_dw.__TABLES__`
ORDER BY row_count DESC;

-- -----------------------------------------------------------------------------
-- Phần 4: Ví dụ kiểm chứng. Chép từng câu để dry-run riêng.
-- -----------------------------------------------------------------------------

/*
-- Kịch bản A: Truy vấn có cắt tỉa phân vùng theo quý, kết quả đo 1.002,13 KB
SELECT
  p.category,
  COUNT(DISTINCT oi.order_id) AS total_orders,
  ROUND(SUM(oi.sale_price), 2) AS net_revenue_usd
FROM `thelook_ecommerce_dw.order_items` oi
JOIN `thelook_ecommerce_dw.products` p
  ON oi.product_id = p.id
WHERE oi.created_ym BETWEEN 202507 AND 202509
  AND oi.status NOT IN ('Cancelled', 'Returned')
GROUP BY p.category
ORDER BY net_revenue_usd DESC
LIMIT 10;

-- Kịch bản B: Truy vấn phễu sự kiện trên toàn thời gian với 4 cột, kết quả đo 145,52 MB
SELECT
  e.traffic_source,
  e.event_type,
  COUNT(DISTINCT e.session_id) AS total_sessions,
  COUNT(e.id) AS total_events
FROM `thelook_ecommerce_dw.events` e
GROUP BY e.traffic_source, e.event_type
ORDER BY total_sessions DESC
LIMIT 50;

-- Kịch bản C: Quét vượt trần, 245.414.620 byte tại lần đo 05/12/2026.
-- Các cột địa lý và phiên chỉ dùng cho số liệu tổng hợp theo chính sách P0.
SELECT
  traffic_source,
  event_type,
  browser,
  city,
  state,
  COUNT(DISTINCT session_id) AS sessions,
  COUNT(id) AS events,
  MIN(created_at) AS first_event,
  MAX(created_at) AS last_event
FROM `querypilot-data01.thelook_ecommerce_dw.events`
GROUP BY traffic_source, event_type, browser, city, state;

-- Kịch bản D: Quyền. Gửi qua bộ kiểm tra chính sách của ứng dụng, kỳ vọng ACCESS_DENIED.
SELECT ip_address
FROM `querypilot-data01.thelook_ecommerce_dw.events`;
*/
