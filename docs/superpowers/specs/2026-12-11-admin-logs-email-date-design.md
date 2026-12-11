# Nhật ký Admin: email người hỏi và lọc theo ngày (#40)

- Ngày: 11/12/2026 · Người làm: Vũ · Nguồn: góp ý demo 10/12, issue #40

## Vấn đề

`GET /logs` chỉ trả `user_id` (UUID) và luôn trả toàn bộ nhật ký mới nhất trước. Admin không biết ai đã hỏi và không xem được theo khoảng thời gian hay theo từng tài khoản.

## Thiết kế

**Trường mới trong mỗi phần tử `items`** (thêm, không đổi trường cũ):

| Trường | Kiểu | Ý nghĩa |
| :--- | :--- | :--- |
| `user_email` | string hoặc null | Email tài khoản của người hỏi |
| `approved_by_email` | string hoặc null | Email người duyệt; null khi chưa duyệt |

- Tra trong Supabase Auth bằng service role (`GET /auth/v1/admin/users/{id}`), chỉ ở server.
- Cache trong bộ nhớ 10 phút theo `user_id`.
- Tra lỗi hoặc tài khoản đã xóa thì trả null, không làm hỏng cả trang.
- Chỉ Admin xem được endpoint này. Email ở đây là email tài khoản nội bộ, không phải dữ liệu khách hàng trong kho (QC-09 vẫn che email trong `question` và `sql`).

**Tham số lọc mới** (đều không bắt buộc, kết hợp được với nhau và với `cursor`):

| Tham số | Định dạng | Ý nghĩa |
| :--- | :--- | :--- |
| `from` | `YYYY-MM-DD` | Từ đầu ngày này, theo giờ Việt Nam (UTC+7) |
| `to` | `YYYY-MM-DD` | Đến hết ngày này, theo giờ Việt Nam |
| `user_id` | UUID | Chỉ lấy lượt của một tài khoản |

- Sai định dạng, hoặc `from` sau `to`, trả `422 INVALID_REQUEST` kèm message tiếng Việt.
- Khi tải trang tiếp, FE gửi lại đúng các tham số lọc cùng `next_cursor`.

## Ngoài phạm vi

- Tìm theo email: FE lấy `user_id` từ dòng nhật ký rồi lọc.
- Lọc theo trạng thái.
