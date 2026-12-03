# #5 · Thiết kế khung backend
GET /api/v1/healthz kiểm tra tiến trình. GET /api/v1/auth/me xác minh token qua Supabase Auth, lấy role từ app_metadata do quản trị viên kiểm soát. Không tin role trong request.
Adapter ban đầu cho phép đếm và tổng hợp một bảng theo allowlist hẹp. Gọi dry-run trước mọi lần chạy. Adapter trả trạng thái cần duyệt từ 50 MiB, chặn trên 200 MiB. Bộ điều phối chỉ truyền SQL đã duyệt từ trạng thái server. Audit lưu trước khi gửi job. Trạng thái lỗi được ghi theo cùng query_id. Luồng hội thoại REST/SSE thuộc giai đoạn triển khai Agent.
Nghiệm thu bằng test không dùng credential, CI trên PR, và thử dịch vụ thật khi có cấu hình môi trường.
