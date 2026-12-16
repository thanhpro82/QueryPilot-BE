# #47 · Đo từng bước theo query_id

Với Uvicorn mức INFO, tìm `"event": "query_step"` và lọc theo query_id. Ví dụ trên PowerShell dùng `docker logs <container> 2>&1 | Select-String -SimpleMatch '<query_id>'`. Log vận hành có tiền tố logger rồi đến JSON. Thời gian lưu phụ thuộc môi trường triển khai. Không thêm trường vào API, màn Admin hoặc bảng audit.

## Phép đo ngày 16/12/2026

Câu E01 đếm đơn tháng 9/2025. Chạy process_plan và process_execute trên nền develop e3bdd56 có thêm đo lường, chưa ghép [PR #70](https://github.com/thanhpro82/QueryPilot-BE/pull/70). Model và embedding qua FPT, metadata Supabase và BigQuery thật. Dùng danh tính thử, snapshot trong bộ nhớ và audit riêng. Dry-run 59.016 byte, trạng thái ready rồi completed.

| Bước | Thời gian (ms) | Input | Output | Input đã cache |
|---|---:|---:|---:|---:|
| planner | 2.682,69 | 1.996 | 74 | 0 |
| rag | 4.322,86 | 32 | — | — |
| sql_generation | 4.644,73 | 9.538 | 154 | 0 |
| estimate | 3.317,88 | — | — | — |
| execute | 4.353,88 | — | — | — |
| insight | 2.142,90 | 346 | 61 | 0 |

Tổng thời gian của sáu bước là 21,46 giây. Ba lần gọi chat dùng 11.880 token input và 289 token output. Embedding dùng thêm 32 token input theo đơn giá riêng. Một lượt chưa đủ để kết luận tỷ lệ cache hay tốc độ điển hình.

## Cách đọc

- elapsed_ms bao gồm công việc của cả bước. RAG gồm metadata, embedding nếu cần và truy xuất mẫu. Sinh SQL gồm đọc ngưỡng tồn. Estimate kiểm tra chính sách và dry-run nếu hợp lệ. Execute gồm kiểm tra lại và thao tác kho. Không tính thời gian người dùng chờ duyệt.
- Mỗi vòng sửa có sql_repair và estimate riêng. Revise đo kiểm tra SQL người dùng sửa, recover đo phục hồi job. Bước bị bỏ qua không tạo dòng.
- gateway_calls đếm lần gọi chat hoặc embedding kể cả retry. usage_calls đếm phản hồi thành công có ít nhất một số token hợp lệ. Nếu ít hơn số lần gọi, số đo có thể thiếu. Chỉ cộng giá trị được báo theo từng trường. Dấu — tương ứng null. Số 0 do gateway báo. cached_tokens nằm trong prompt_tokens.
- error_type chỉ ghi loại lỗi thoát khỏi bước. Giá trị null vẫn có thể đi cùng quyết định chặn hợp lệ hoặc fallback nội bộ. Khi insight timeout, kết quả có thể vẫn completed nhờ diễn giải dự phòng.
- Không ghi nội dung prompt, SQL, kết quả, thông tin người dùng hay thông báo ngoại lệ vào sự kiện này. Chạy `pytest -q tests/test_step_metrics.py tests/test_preview_model.py tests/test_sql_repair.py tests/test_query_plan.py` để kiểm tra.
