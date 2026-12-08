# Kế hoạch triển khai biểu đồ, diễn giải và hỏi lại 2 vòng · BE #18

1. Tạo `src/querypilot/result_presentation.py` cho `build_chart_spec()` và `fallback_insight()`, viết unit tests bao phủ `bar`, `line`, chọn cột `y` ưu tiên doanh thu/tỷ lệ, kết quả 0–1 dòng và dữ liệu không vẽ được biểu đồ.
2. Mở rộng `src/querypilot/sql_policy.py` hỗ trợ biểu thức phễu/tỷ lệ (`COUNTIF`, `SAFE_DIVIDE`, `IF`, `CASE`, `HAVING`, `COUNT(DISTINCT IF(...))`), đồng thời bổ sung test bảo đảm literal trần, PII và `cost` vẫn bị chặn.
3. Cập nhật `src/querypilot/preview_model.py` (khuôn `plan()` 1–2 câu + `summary` khi hết vòng, thêm `summarize()` tạo `insight` tiếng Việt) và `src/querypilot/query_plan.py` (`MAX_CLARIFICATIONS = 2`, đưa kết luận vào `error.message`, gắn `chart_spec` + `insight` kèm fallback).
4. Áp dụng 2 góp ý từ review PR #25 tại `src/querypilot/warehouse.py` (`result_cell` cho `ARRAY`/`STRUCT`) và `src/querypilot/preview_store.py` (tăng `revision` động).
5. Chạy `ruff check .` và `pytest`, cập nhật `WORKLOG.md`, `docs/reports/nhat-ky-vu.md`, push nhánh và mở PR về `develop`.
