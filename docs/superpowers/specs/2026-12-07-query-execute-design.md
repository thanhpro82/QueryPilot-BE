# Thực thi SQL đã được kiểm tra · BE #18

Hoàn thiện `POST /api/v1/query/execute` theo hợp đồng API. Body nhận `query_id`, `version` và `approved`. Backend xác minh JWT và truy vấn của người sở hữu. Sai phiên bản hoặc trạng thái không cho chạy trả `409 STALE_PLAN`. Lượt cần duyệt mà thiếu xác nhận trả `409 APPROVAL_REQUIRED` và giữ preview. Lượt chờ duyệt quá 15 phút chuyển `cancelled` khi đọc hoặc yêu cầu chạy. Preview cũ lấy `created_at` làm mốc dự phòng.

Postgres chuyển snapshot sang `executing` bằng một PATCH có điều kiện theo chủ sở hữu, phiên bản và trạng thái. Chỉ request thắng mới khởi chạy background task. Snapshot lưu một mã BigQuery job cố định cho từng query và phiên bản trước khi gọi kho dữ liệu. Gửi lại execute cùng phiên bản đọc trạng thái hiện hành và trả 202 khi đang chạy hoặc 200 khi đã có kết quả. Lỗi cuối giữ lại trạng thái để theo dõi.

Warehouse kiểm tra lại SQL và dry-run trước khi thực thi, giới hạn bytes billed và ghi audit trước khi gửi job. Nếu số byte mới khiến lượt cần duyệt, backend trả snapshot chờ duyệt. Nếu vượt trần hoặc mất quyền, backend chặn. Snapshot hoàn tất giữ SQL và số byte từ preview, trả tối đa 1.000 dòng, tên cột và diễn giải từ số dòng thực tế. Biểu đồ để null trong phần bàn giao này.

Worker dùng FastAPI Background Tasks cùng cơ chế preview hiện có. Khôi phục task sau khi tiến trình chết và các API revise/cancel riêng là phần triển khai tiếp theo. Khi ghép môi trường, chạy migration 001 và 002 trên Supabase dev rồi kiểm tra với JWT thử nghiệm.
