-- Kiểm chứng giá trị mẫu của các cột phân loại trước khi nạp schema_metadata.sample_values.
-- Chạy được trong BigQuery console. Đo ngày 08/12/2026: dry-run 75.747.324 byte, chủ yếu từ bảng events.
SELECT 'orders.status' AS col, status AS value, COUNT(*) AS n FROM `querypilot-data01.thelook_ecommerce_dw.orders` GROUP BY 2
UNION ALL SELECT 'orders.gender', gender, COUNT(*) FROM `querypilot-data01.thelook_ecommerce_dw.orders` GROUP BY 2
UNION ALL SELECT 'order_items.status', status, COUNT(*) FROM `querypilot-data01.thelook_ecommerce_dw.order_items` GROUP BY 2
UNION ALL SELECT 'products.category', category, COUNT(*) FROM `querypilot-data01.thelook_ecommerce_dw.products` GROUP BY 2
UNION ALL SELECT 'products.department', department, COUNT(*) FROM `querypilot-data01.thelook_ecommerce_dw.products` GROUP BY 2
UNION ALL SELECT 'inventory_items.product_category', product_category, COUNT(*) FROM `querypilot-data01.thelook_ecommerce_dw.inventory_items` GROUP BY 2
UNION ALL SELECT 'inventory_items.product_department', product_department, COUNT(*) FROM `querypilot-data01.thelook_ecommerce_dw.inventory_items` GROUP BY 2
UNION ALL SELECT 'distribution_centers.name', name, COUNT(*) FROM `querypilot-data01.thelook_ecommerce_dw.distribution_centers` GROUP BY 2
UNION ALL SELECT 'users.gender', gender, COUNT(*) FROM `querypilot-data01.thelook_ecommerce_dw.users` GROUP BY 2
UNION ALL SELECT 'users.country', country, COUNT(*) FROM `querypilot-data01.thelook_ecommerce_dw.users` GROUP BY 2
UNION ALL SELECT 'users.traffic_source', traffic_source, COUNT(*) FROM `querypilot-data01.thelook_ecommerce_dw.users` GROUP BY 2
UNION ALL SELECT 'events.browser', browser, COUNT(*) FROM `querypilot-data01.thelook_ecommerce_dw.events` GROUP BY 2
UNION ALL SELECT 'events.traffic_source', traffic_source, COUNT(*) FROM `querypilot-data01.thelook_ecommerce_dw.events` GROUP BY 2
UNION ALL SELECT 'events.event_type', event_type, COUNT(*) FROM `querypilot-data01.thelook_ecommerce_dw.events` GROUP BY 2
ORDER BY col, n DESC
