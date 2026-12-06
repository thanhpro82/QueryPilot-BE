-- Chạy sau khi script dry_run_seed_queries.sql đã xong, đợi khoảng 10 giây.
-- Mỗi mã lấy lần chạy gần nhất trong 1 ngày qua.
-- bytes_quet là số byte thực tế xử lý, bằng số dry-run ước tính với các bảng này.
-- cache_hit phải là false, nếu true thì bytes_quet bằng 0 và cần chạy lại khi đã tắt cache.
SELECT
  UPPER(l.value) AS ma,
  j.total_bytes_processed AS bytes_quet,
  ROUND(j.total_bytes_processed / 1048576, 1) AS mb_quet,
  CASE
    WHEN j.total_bytes_processed < 52428800 THEN 'ready'
    WHEN j.total_bytes_processed <= 209715200 THEN 'awaiting_approval'
    ELSE 'blocked'
  END AS trang_thai_hitl,
  (SELECT s.records_written FROM UNNEST(j.job_stages) AS s ORDER BY s.id DESC LIMIT 1) AS so_dong,
  j.cache_hit,
  j.error_result.message AS loi
FROM `querypilot-data01`.`region-us`.INFORMATION_SCHEMA.JOBS_BY_USER AS j,
  UNNEST(j.labels) AS l
WHERE j.creation_time > TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 1 DAY)
  AND l.key = 'seed'
  AND j.statement_type = 'SELECT'
QUALIFY ROW_NUMBER() OVER (PARTITION BY l.value ORDER BY j.creation_time DESC) = 1
ORDER BY j.creation_time;
