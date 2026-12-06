-- Phân bố tồn kho theo danh mục tại kho Chicago, phục vụ sửa câu M03 và trả lời O-03.
-- Dòng có category rỗng là tổng của cả kho.
WITH ton AS (
  SELECT ii.product_id,
    ANY_VALUE(ii.product_category) AS category,
    COUNTIF(ii.sold_at IS NULL) AS ton_kho
  FROM `querypilot-data01.thelook_ecommerce_dw.inventory_items` AS ii
  JOIN `querypilot-data01.thelook_ecommerce_dw.distribution_centers` AS dc
    ON ii.product_distribution_center_id = dc.id
  WHERE dc.name = 'Chicago IL'
  GROUP BY ii.product_id
)
SELECT category,
  COUNT(*) AS so_san_pham,
  COUNTIF(ton_kho < 10) AS duoi_10,
  COUNTIF(ton_kho < 3) AS duoi_3,
  COUNTIF(ton_kho = 0) AS het_hang,
  APPROX_QUANTILES(ton_kho, 4) AS tu_phan_vi,
  MAX(ton_kho) AS ton_lon_nhat
FROM ton
GROUP BY ROLLUP(category)
ORDER BY category IS NOT NULL, duoi_10 DESC;
