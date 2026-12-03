-- =============================================================================
-- QueryPilot (DATA-01) — Google BigQuery Setup Script (TheLook E-Commerce)
-- GCP Project ID: `querypilot-data01` (Tương thích 100% BigQuery Free Sandbox!)
-- Phụ trách: Mai (@meo225) — Issue #1
--
-- LƯU Ý KỸ THUẬT QUAN TRỌNG (TẠI SAO DÙNG `RANGE_BUCKET` THEO `created_ym`):
--   Trong chế độ BigQuery Free Sandbox (không gắn thẻ thanh toán), Google áp
--   cứng `partition_expiration_days = 60` lên bảng `PARTITION BY DATE(...)`,
--   làm mất toàn bộ dữ liệu lịch sử cũ hơn 60 ngày (2019 -> Quý 3/2026).
--   Giải pháp chuẩn: Tạo cột phân vùng số nguyên `created_ym` (YYYYMM, ví dụ
--   202509) kết hợp `PARTITION BY RANGE_BUCKET(created_ym, ...)` + `CLUSTER BY`:
--     1. Giữ nguyên vẹn 100% ~3,2+ triệu dòng (2019-2026) trên Free Sandbox!
--     2. Vẫn thực hiện Partition Pruning thật theo tháng/quý/năm khi `dry_run`!
-- =============================================================================

-- -----------------------------------------------------------------------------
-- PHẦN 1: TẠO DATASET ĐÍCH (Location = US để khớp bigquery-public-data)
-- -----------------------------------------------------------------------------
CREATE SCHEMA IF NOT EXISTS `thelook_ecommerce_dw`
OPTIONS (
  location = 'US',
  description = 'QueryPilot (DATA-01) — TheLook E-Commerce Analytics Warehouse (Partitioned & Clustered)'
);

-- -----------------------------------------------------------------------------
-- PHẦN 2: SAO CHÉP ĐẦY ĐỦ 7 BẢNG VỚI PARTITION (RANGE_BUCKET YYYYMM) & CLUSTER
-- -----------------------------------------------------------------------------

-- 2.1. distribution_centers (Dimension nhỏ — 10 dòng)
CREATE OR REPLACE TABLE `thelook_ecommerce_dw.distribution_centers` AS
SELECT
  id,
  name,
  latitude,
  longitude
FROM `bigquery-public-data.thelook_ecommerce.distribution_centers`;

-- 2.2. products (Dimension — ~29.120 dòng)
CREATE OR REPLACE TABLE `thelook_ecommerce_dw.products`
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

-- 2.3. users (Dimension — ~100.000 dòng)
DROP TABLE IF EXISTS `thelook_ecommerce_dw.users`;
CREATE TABLE `thelook_ecommerce_dw.users`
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

-- 2.4. orders (Fact — ~125.000+ dòng)
DROP TABLE IF EXISTS `thelook_ecommerce_dw.orders`;
CREATE TABLE `thelook_ecommerce_dw.orders`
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

-- 2.5. order_items (Fact chính tính doanh thu — ~181.000+ dòng)
DROP TABLE IF EXISTS `thelook_ecommerce_dw.order_items`;
CREATE TABLE `thelook_ecommerce_dw.order_items`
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

-- 2.6. inventory_items (Fact tồn kho vật lý — ~490.000+ dòng)
DROP TABLE IF EXISTS `thelook_ecommerce_dw.inventory_items`;
CREATE TABLE `thelook_ecommerce_dw.inventory_items`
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

-- 2.7. events (Fact clickstream lớn nhất — ~2.430.000+ dòng)
DROP TABLE IF EXISTS `thelook_ecommerce_dw.events`;
CREATE TABLE `thelook_ecommerce_dw.events`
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
-- PHẦN 3: KIỂM TRA SỐ LƯỢNG BẢN GHI & DUNG LƯỢNG SAU KHI NẠP
-- (Kỳ vọng: bảng `events` có ~2.4 triệu dòng, tổng 7 bảng ~3.2+ triệu dòng!)
-- -----------------------------------------------------------------------------
SELECT
  table_id AS table_name,
  row_count,
  ROUND(size_bytes / (1024 * 1024), 2) AS size_mb
FROM `thelook_ecommerce_dw.__TABLES__`
ORDER BY row_count DESC;

-- -----------------------------------------------------------------------------
-- PHẦN 4: 3 TRUY VẤN KIỂM CHỨNG `dry_run` (totalBytesProcessed)
-- (Copy từng câu sang 1 tab SQL trống mới để xem góc phải trên: "This query will process X MB")
-- -----------------------------------------------------------------------------

-- [CASE A — NHẸ / PARTITION PRUNING 1 QUÝ]: Kỳ vọng ~1 - 5 MB (< 50 MB -> Auto-run)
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

-- [CASE B — TRUNG BÌNH / QUÉT PHỄU WEB TOÀN THỜI GIAN 4 CỘT]: Kỳ vọng ~100 - 150 MB (50–200 MB -> HITL)
SELECT
  e.traffic_source,
  e.event_type,
  COUNT(DISTINCT e.session_id) AS total_sessions,
  COUNT(e.id) AS total_events
FROM `thelook_ecommerce_dw.events` e
GROUP BY e.traffic_source, e.event_type
ORDER BY total_sessions DESC
LIMIT 50;

-- [CASE C — NẶNG / FULL TABLE SCAN KHÔNG LỌC PARTITION NHIỀU CỘT]: Kỳ vọng ~280 - 350 MB (> 200 MB -> Chặn vượt trần)
SELECT
  e.session_id,
  e.ip_address,
  e.uri,
  e.browser,
  e.city,
  e.state,
  e.traffic_source,
  e.event_type,
  u.email
FROM `thelook_ecommerce_dw.events` e
LEFT JOIN `thelook_ecommerce_dw.users` u
  ON e.user_id = u.id
LIMIT 1000;
