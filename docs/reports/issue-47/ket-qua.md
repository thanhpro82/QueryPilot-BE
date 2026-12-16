# P1 · Cache khi đổi ví dụ và vòng phản hồi

Ngày 15/12/2026 · BE nền e3bdd56 · [FE #23](https://github.com/thanhpro82/QueryPilot-FE/pull/23) tại 1c81702 · [Số đo từng lượt](usage.json)

## Khi ví dụ thay đổi, phần nào được dùng lại?

LangGraph giữ riêng schema và danh sách ví dụ. Khi gọi model, schema, glossary, ngày UTC và ngưỡng tồn nằm trong system. Câu hỏi cùng ba ví dụ gần nhất đi trong user. Model vẫn sinh SQL cho từng câu. Khi sửa SQL, graph dùng lại bộ ví dụ của lượt đó và loại mẫu nhắc tới cột bị ẩn. Việc kiểm tra SQL, dry-run và HITL giữ nguyên.

| Phép đo | Input | Đã cache | Chưa cache | Output | Tổng thời gian gọi model | Khớp gold |
|---|---:|---:|---:|---:|---:|---:|
| A · Bản cũ, 41 mẫu | 57.678 | 0 | 57.678 | 1.182 | 32,55 s | 5/6 |
| B · Bản mới, 41 mẫu | 57.682 | 44.920 | 12.762 | 1.114 | 64,31 s | 6/6 |
| C · Bản mới, bỏ FS21, chỉ 4 câu đổi ví dụ | 38.827 | 35.936 | 2.891 | 737 | 9,34 s | 4/4 |

**B giảm 44.916 token chưa cache (77,9%), tổng input tăng 4.** Lượt B đầu chưa trúng cache, năm lượt sau mỗi lượt trúng 8.984 token. Muốn tính tiền cần đơn giá input thường, đọc/ghi cache và output của gói FPT. Chưa có căn cứ kết luận tiết kiệm 77,9% chi phí. B chậm hơn trong lần đo này, hai lượt đầu mất 15,09 và 24,17 giây. Có lỗi kết nối khi lấy embedding và gọi model, đã chạy tiếp các lượt còn thiếu. Bảng chỉ tính phản hồi thành công có usage, chưa gồm thời gian thử lại. Chưa cô lập tải gateway.

**M02** hỏi tỷ lệ hoàn trả đồ nữ năm 2025. Gold yêu cầu một cột tỷ lệ. A trả thêm department nên phép so kết quả thất bại. B khớp gold. Một lần chạy chưa chứng minh đổi cấu trúc prompt làm tăng độ chính xác.

## Bỏ một mẫu có ảnh hưởng gì?

FS21 xuất hiện nhiều nhất trong nhóm thử. Khi bỏ FS21 trong bộ nhớ, E01, E02, E04, M01 đổi danh sách ví dụ. Cả bốn đều khớp gold ở B và C, chênh lệch 0 điểm phần trăm. E03 và M02 giữ nguyên ví dụ nên không chạy lại ở C. Chưa thể suy rộng sang các mẫu khác hay quyết định xóa FS21. Khi xét một mẫu mới, đo cùng câu trước và sau, kiểm tra cả câu từng đúng nay sai, tách riêng câu giống hệt mẫu. Nếu có hồi quy, Admin tắt mẫu và đo lại.

### Cách đối chiếu

- Sáu câu seed trong [golden_vi.yaml](../../../eval/datasets/golden_vi.yaml), mỗi cấu hình một lượt/câu. Dùng Azure:gpt-5.6-luna qua FPT, Qwen embedding, schema full, ngưỡng tồn 3, 41 mẫu seed trong bộ nhớ. Tìm cosine chính xác. Đây là đo bước sinh SQL, chưa bao gồm planner và độ trễ Supabase.
- Chạy A và B xen kẽ, giữ cùng ví dụ theo từng câu. Lấy prompt_tokens và cached_tokens từ usage, lấy hiệu để tính phần chưa cache. Dùng [results_match](../../../src/querypilot/evaluation/scoring.py) đối chiếu dòng kết quả với gold theo order_sensitive.
- BigQuery kiểm tra policy và dry-run, chỉ thực thi dưới 50 MiB, không tự duyệt. Dùng lại kết quả khi SQL chuẩn hóa trùng nhau. 16 lượt thực thi duy nhất báo tổng 9.544.945 byte xử lý, kể cả lượt báo 0. Audit ghi riêng ở máy thử.

## Kiểm thử FE #23 với BE #60

Hai phiên Edge chạy client real của FE, FastAPI trên loopback, PostgreSQL riêng bằng PGlite với pgvector và migration 002, 003, 009. Dùng danh tính thử, hội thoại dựng sẵn, kho snapshot trong bộ nhớ và cầu nối SQL cục bộ thay PostgREST. Qwen tạo vector thật cho câu thử công khai. Chưa kiểm chứng đăng nhập Supabase, RLS, tìm gần đúng trên kho lớn hoặc chất lượng câu trả lời tiếp theo.

| Thao tác | Quan sát |
|---|---|
| Analyst bấm 👍 | POST feedback 204. Mẫu pending, chưa có vector. Admin thấy câu hỏi, SQL và một dòng mẫu. |
| Đổi sang 👎 khi chờ, rồi 👍 lại | Cờ feedback_withdrawn bật, FE hiện “Người gửi đã rút lượt 👍”. Bấm lại thì cờ tắt. |
| Admin duyệt | HTTP 200, approved, vector 1.536 chiều. Hàm match_few_shot_examples tìm thấy chính mẫu bằng vector đã lưu. |
| Đổi sang 👎 sau duyệt | Mẫu vẫn được tìm thấy. Migration 009 chỉ đánh dấu rút phản hồi khi pending. |
| Admin tắt → bật → tắt | Ba lần PATCH 200. Số lần khớp tương ứng 0 → 1 → 0. Khi tắt, bản ghi và vector còn trong DB. |

Tắt là loại khỏi truy xuất. Không có bước tự xóa theo tuổi hay đánh giá lại độ đúng tự động trong luồng này. Câu mới thiếu mẫu tương tự vẫn qua sinh SQL. Chỉ khi có phản hồi tích cực đủ điều kiện mới đề xuất cho Admin.

FE chạy đúng công tắc trên Turbopack. Khi ép chạy Webpack, công tắc có kích thước 0 × 0. Next dev còn cảnh báo kiểm tra instant navigation. Endpoint alerts/low-stock trả 404 trên BE nền này, độc lập với feedback. Không sửa FE hoặc dữ liệu Supabase dùng chung.

Kiểm tra BE bằng `ruff check .`, `ruff check scripts/run_question_suite.py` và `pytest -q` đạt 724 test.
