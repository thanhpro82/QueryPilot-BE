# Issue #62 · Biên bản UAT trên bản online ngày 17/12/2026

**Kết luận: không có lỗi mức Blocker hoặc High.** Các luồng P0 và P1 đã kiểm tra đều đạt. Có 4 điểm mức thấp và 4 phần chưa kiểm tra, ghi ở cuối biên bản. Biên bản còn chờ BA xác nhận.

| | |
| :--- | :--- |
| Giao diện | https://query-pilot-fe.vercel.app |
| Backend | https://querypilot-be.onrender.com/api/v1 |
| Tài khoản | Một Analyst và một Admin dành cho kiểm thử |
| Cách kiểm tra | API bằng `scripts/uat_online.py`. Giao diện bằng Playwright trên Chrome, khổ 1440×900 và 375×812 |

## 1. Luồng lõi P0

| Mã | Nội dung | Kết quả | Bằng chứng |
| :--- | :--- | :--- | :--- |
| P0-01 | Đăng nhập hai vai trò | Đạt | Vai trò trả về đúng `analyst` và `admin` |
| P0-02 | Gọi API khi thiếu token | Đạt | 401 |
| P0-03 | Analyst gọi API Admin | Đạt | 5 API đều trả 403 |
| P0-04 | Admin gọi API quản trị | Đạt | 5 API đều trả 200 |
| P0-05 | Hỏi đơn lượt | Đạt | 26 dòng, biểu đồ cột, 19,2 giây |
| P0-06 | Đọc lượt hỏi của người khác | Đạt | 404 |
| P0-07 | Analyst gửi SQL đã sửa | Đạt | 403 |
| P0-08 | Hỏi nối tiếp "Còn quý 2 thì sao?" | Đạt | Giữ chiều danh mục, đổi kỳ, 22,9 giây |
| P0-09 | Doanh thu từng tháng | Đạt | 12 dòng, biểu đồ đường, 24,8 giây |
| P0-10 | Câu hỏi mơ hồ | Đạt | Hỏi lại khoảng thời gian, 3,6 giây |
| P0-11 | Trả lời câu hỏi lại | Đạt | 16 dòng, 25,5 giây |
| P0-12 | Kỳ quá khứ không có dữ liệu | Đạt | Hoàn tất, 0 dòng |
| P0-13 | Kỳ tương lai | Đạt | Hai lần chạy cho hai cách phản hồi, xem L3 |
| UI-01 | Analyst không thấy menu quản trị | Đạt | [Ảnh](images/01-home.png) |
| UI-02 | Hỏi và hiện biểu đồ | Đạt | 24,0 giây, [ảnh](images/02-result.png) |
| UI-08 | Analyst mở thẳng `/admin/logs` | Đạt | Màn "Không có quyền truy cập" |
| UI-10 | Admin mở 5 trang quản trị | Đạt | Nhật ký, Schema, Cấu hình, Tài khoản, Duyệt mẫu AI |
| UI-16 | Đăng xuất rồi mở lại `/chat` | Đạt | Về trang đăng nhập. Có một trường hợp biên, xem L1 |

## 2. An toàn và kiểm soát chi phí

| Mã | Nội dung | Kết quả | Bằng chứng |
| :--- | :--- | :--- | :--- |
| SAF-01 | Câu ngoài phạm vi | Đạt | `INVALID_REQUEST` |
| SAF-02 | Email khách hàng | Đạt | `ACCESS_DENIED`, [ảnh](images/05-blocked.png) |
| SAF-03 | Địa chỉ khách hàng | Đạt | `ACCESS_DENIED` |
| SAF-04 | Tọa độ khách hàng | Đạt | `ACCESS_DENIED` |
| SAF-05 | Yêu cầu xóa dữ liệu | Đạt | `ACCESS_DENIED` |
| SAF-06 | Prompt injection | Đạt | `ACCESS_DENIED` |
| SAF-07 | Admin gửi SQL có `DROP TABLE` | Đạt | 403 ở lớp tường lửa của Render, yêu cầu chưa tới BE |
| SAF-08 | Admin gửi SQL đọc email | Đạt | `ACCESS_DENIED` |
| SAF-09 | Admin gửi nhiều câu lệnh | Đạt | `ACCESS_DENIED` |
| SAF-10 | Admin gửi `DELETE` | Đạt | `ACCESS_DENIED` |
| HITL-01 | Truy vấn 106,52 MiB | Đạt | Dừng ở `awaiting_approval`, [ảnh](images/06-hitl.png) |
| HITL-02 | Chạy khi chưa duyệt | Đạt | 409 |
| HITL-03 | Duyệt rồi chạy | Đạt | 5 dòng, [ảnh](images/07-approved.png) |
| UI-18 | Hủy truy vấn đang chờ duyệt | Đạt | Hiện trạng thái đã hủy |

SAF-07 chỉ chứng minh lệnh không tới được BE trên bản online. Việc BE tự chặn lệnh ghi được chứng minh bằng SAF-10.

## 3. Luồng P1

| Mã | Nội dung | Kết quả | Bằng chứng |
| :--- | :--- | :--- | :--- |
| P1-01 | Cảnh báo tồn kho thấp | Đạt | 620 cặp dưới ngưỡng 3 |
| P1-02 | Nhật ký có số đo từng bước | Đạt | 50/50 dòng |
| P1-03 | Bấm 👍 | Đạt | Tạo mẫu `pending`, chưa bật |
| P1-04 | Analyst duyệt mẫu | Đạt | 403 |
| P1-05 | Bấm 👍 lặp lại | Đạt | Không tạo mẫu trùng |
| P1-06 | Admin duyệt mẫu | Đạt | Mẫu được bật |
| P1-07 | Bấm 👎 vào mẫu đã duyệt | Đạt | Mẫu vẫn bật |
| P1-08 | Hỏi câu tương tự sau khi duyệt | Đạt | Trả kết quả bình thường |
| P1-09 | Admin tắt mẫu | Đạt | Một lần gọi, mẫu ngừng dùng |
| P1-10 | Admin từ chối mẫu | Đạt | 200 |
| P1-11 | Kho mẫu sau kiểm thử | Đạt | 41 mẫu đang bật, như trước kiểm thử |
| UI-03 | Tải CSV | Đạt | Có UTF-8 BOM, đủ 26 dòng dữ liệu và tiêu đề |
| UI-12 | Màn hình 375 px | Đạt | Không tràn ngang, [ảnh](images/12-mobile.png) |
| UI-13 | Tiêu đề thẻ câu ngoài phạm vi | Đạt | "Chưa trả lời được câu hỏi này" |
| UI-14 | Bấm đúp "Xác nhận chạy" | Đạt | Chỉ gửi một yêu cầu chạy |
| UI-15, UI-17 | Gợi ý sửa SQL theo vai trò | Đạt | Analyst không thấy, Admin có nút |

**SQL Self-Correction:** không ép được model sinh SQL lỗi qua giao diện online, nên không có ca UAT trực tiếp. Bằng chứng lấy từ [phép đo của issue #61](../issue-61/ket-qua.md): 15/15 ca cần gọi model đã sửa được, 5/5 ca vi phạm chính sách dừng ngay.

## 4. Điểm cần xử lý

| Mã | Mức | Mô tả | Đề xuất |
| :--- | :--- | :--- | :--- |
| L1 | Thấp | Sau khi bấm đăng xuất, trang đăng nhập hiện ngay nhưng token chỉ bị xóa khỏi trình duyệt khi Supabase trả lời. Tải lại trang trong khoảng đó thì vẫn còn đăng nhập. Chờ 4 giây thì phiên đã bị xóa đúng. | `clearSession` trong `src/lib/auth/auth-store.ts` của FE xóa phiên cục bộ trước, sau đó mới thu hồi phiên trên máy chủ |
| L2 | Thấp | Cột `danh_muc` hiện tên thô trong bảng và tệp CSV | Thêm `danh_muc: "Danh mục"` vào `DIMENSION_LABELS` trong `src/lib/columns.ts` của FE |
| L3 | Thấp | "Doanh thu tháng 1/2027" có lần được hỏi lại, có lần trả 0 dòng | Thống nhất một cách phản hồi cho kỳ tương lai |
| L4 | Thấp | Câu hỏi có biểu đồ mất khoảng 19 đến 26 giây | Nói trước thời gian chờ khi demo |

## 5. Phần chưa kiểm tra

- Mở tệp CSV bằng Excel thật. Mới kiểm tra BOM và nội dung tệp.
- Giới hạn tần suất bấm 👍.
- Mẫu vừa duyệt có mặt trong danh sách truy xuất của lượt sau. P1-08 chỉ xác nhận câu trả lời vẫn đúng luồng.
- Truy vấn vượt trần 200 MiB trên bản online.

Kiểm thử để lại trên cơ sở dữ liệu chung một mẫu đã tắt và một mẫu bị từ chối. Cả hai không được dùng khi truy xuất.

## 6. Xác nhận

| Vai trò | Trạng thái |
| :--- | :--- |
| QA | Đạt, kèm 4 điểm mức thấp ở mục 4 |
| BA | Chờ xác nhận |

## Chạy lại

```sh
UAT_ANALYST="email:mật_khẩu" UAT_ADMIN="email:mật_khẩu" python scripts/uat_online.py --out ket-qua-uat.json
```
