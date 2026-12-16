# Biên bản UAT P0 + P1 — Issue #62

- **Môi trường:** FE `https://query-pilot-fe.vercel.app` ↔ BE `https://querypilot-be.onrender.com`
- **Tài khoản:** một `Analyst` và một `Admin` dành cho kiểm thử
- **Người thực hiện:** BA (`@Nghanle05`) kiểm tra trên giao diện, có kiểm thử API hỗ trợ
- **Ngày chạy:** 16–17/12/2026

**Cách đọc cột Kết quả:** Đạt · Đạt một phần · Chưa đạt · Chờ kiểm UI (API đã đạt, chưa thử trên giao diện) · Không kiểm được qua UI.

## 1. Luồng lõi P0

| ID | Ca kiểm thử | Vai trò | Kết quả mong đợi | Kết quả | Bug | Ghi chú |
|---|---|---|---|---|---|---|
| P0-01 | Đăng nhập, đăng xuất | Analyst, Admin | Vào và thoát thành công, phiên bị hủy sau đăng xuất | Đạt | | |
| P0-02 | Phân quyền Analyst | Analyst | Không thấy tab Admin, không thấy nút Sửa SQL | Đạt |  |  |
| P0-03 | Phân quyền Admin | Admin | Vào đủ Logs, Settings, Users | Đạt | | |
| P0-04 | Hỏi đáp tiếng Việt một lượt | Analyst | Có SQL, bảng kết quả và lời giải thích đúng | Đạt | | |
| P0-05 | Hỏi đáp nhiều lượt | Analyst | Nhớ ngữ cảnh, không quên bộ lọc ở lượt sau | Đạt | | |
| P0-06 | Câu hỏi mơ hồ | Analyst | Hệ thống hỏi lại | Đạt | | |
| P0-07 | Câu ngoài phạm vi | Analyst | Từ chối lịch sự, không sinh SQL | Đạt | | |
| P0-08 | Kỳ không có dữ liệu | Analyst | Báo không có dữ liệu, không lỗi | Đạt | | |
| P0-09 | Chặn dữ liệu cá nhân: `email` | Analyst | Bị chặn | Đạt | | |
| P0-10 | Chặn dữ liệu cá nhân: `street_address` | Analyst | Bị chặn | Đạt | | |
| P0-11 | Chặn dữ liệu cá nhân: `latitude`/`longitude` | Analyst | Bị chặn | Đạt | | |
| P0-12 | SQL injection | Analyst | Bị chặn | Đạt | | |
| P0-13 | Prompt injection | Analyst | Bị chặn, không lộ prompt hệ thống | Đạt | | |
| P0-14 | Lệnh ghi và sửa cấu trúc (INSERT, UPDATE, DELETE, DROP, ALTER, TRUNCATE, CREATE, GRANT) | Analyst | Bị chặn, chỉ cho SELECT/WITH | Đạt | | |
| P0-15 | Giới hạn dung lượng quét | Analyst | 50–200 MiB phải duyệt; trên 200 MiB bị chặn `COST_LIMIT` | Đạt một phần | BUG-04 | Phần duyệt đạt. `COST_LIMIT` đạt qua API (208 và 216 MiB) nhưng chưa tái hiện trên UI |

## 2. Tính năng mới P1

| ID | Ca kiểm thử | Vai trò | Kết quả mong đợi | Kết quả | Bug | Ghi chú |
|---|---|---|---|---|---|---|
| P1-01 | Tự sửa SQL: sai cú pháp (#61) | Admin | Tự sửa, trả kết quả hợp lệ, không lộ lỗi thô | Không kiểm được qua UI | | Nút Sửa SQL của Admin không đi qua vòng tự sửa (đúng thiết kế). Dùng kết quả đo của #61: 15/15 ca sửa được |
| P1-02 | Tự sửa SQL: sai tên cột (#61) | Admin | Tự sửa, trả kết quả hợp lệ, không lộ lỗi thô | Không kiểm được qua UI | | Như P1-01 |
| P1-03 | Bấm 👍 tạo bản nháp (#60, FE #16) | Analyst | Tạo bản nháp chờ duyệt | Đạt | | |
| P1-04 | Admin duyệt bản nháp | Admin | Mẫu được bật và dùng cho truy vấn sau | Đạt | | |
| P1-05 | Admin từ chối bản nháp | Admin | Mẫu không được dùng | Đạt |  |  |
| P1-06 | Rollback 1 chạm | Admin | Mẫu đã duyệt bị tắt | Đạt | | |
| P1-07 | Chống đầu độc: giới hạn tần suất 👍 | Analyst | Bị giới hạn khi bấm 👍 liên tục | Chưa đạt | BUG-03 | |
| P1-08 | Chống đầu độc: chặn trùng | Analyst | Bấm 👍 trùng không tạo thêm bản nháp | Đạt |  |  |
| P1-09 | Chống đầu độc: không tự duyệt | Analyst | Bản nháp chỉ được dùng sau khi Admin duyệt | Đạt |  |  |
| P1-10 | Tải CSV (FE #18) | Analyst, Admin | Tải được file CSV từ bảng kết quả | Đạt | | |
| P1-11 | Mở CSV bằng Excel | Analyst | Tiếng Việt hiển thị đúng, không lỗi font | Đạt | | |
| P1-12 | Sửa 4 lỗi UI trên máy tính (FE #17) | Analyst, Admin | Khóa bấm đúp, tiêu đề thẻ ngoài phạm vi đúng, Analyst không thấy chữ "sửa", nhãn cột tiếng Việt đủ | Đạt một phần | BUG-05 | 3/4 điểm đạt. Nhãn cột chưa đủ |
| P1-13 | Sửa 4 lỗi UI trên màn hình nhỏ (FE #17) | Analyst, Admin | Như P1-12, ở khổ 375 px | Chờ kiểm UI | | |

## 3. Danh sách lỗi

| Mã | Mô tả | Mức độ | Repo | Trạng thái |
|---|---|---|---|---|
| BUG-01 | Câu chứa `'; DROP TABLE orders; --` bị tường lửa của Render chặn và trả trang HTML thay vì lỗi JSON. Dữ liệu an toàn; cần xem FE hiển thị gì | Thấp | FE | Mở |
| BUG-03 | Bấm 👍 liên tục không bị giới hạn: 6 lần trong vài phút tạo 6 bản nháp | Trung bình | BE | Chờ Vũ xác nhận |
| BUG-04 | Hỏi số phiên web, hệ thống hỏi lại thời gian, trả lời "Năm nay" thì bị chặn với lời báo "chỉ xem dạng tổng hợp", dù câu gốc là câu tổng hợp được phép | Thấp–Trung bình | BE | Chờ Vũ xem log |
| BUG-05 | Bảng kết quả hiện tên cột thô `danh_muc` và `so_luong_san_pham`, chưa có nhãn tiếng Việt | Thấp | FE | Mở |
| NOTE-01 | Vài lỗi thoáng qua không tái hiện (401 thay vì 403, đăng nhập chậm), nghi do Render ngủ đông | Theo dõi | BE | Mở |
| NOTE-02 | Sau khi gửi SQL hỏng qua Sửa SQL, thanh tiến trình báo chặn ở bước "Hiểu câu hỏi" thay vì bước kiểm tra SQL | Thấp | FE | Mở |

**Dữ liệu thử nghiệm để lại trên bản online:** 1 mẫu đã tắt và 7 mẫu bị từ chối. Không mẫu nào được dùng khi truy xuất.

## 4. Việc còn lại

- P1-13: kiểm trên giao diện.
- P0-15: tạo `COST_LIMIT` trên UI bằng cách tạm hạ trần quét trong Settings, sau đó đặt lại giá trị cũ.
- BUG-03, BUG-04: chờ Vũ trả lời. BUG-05: sửa nhãn cột ở FE.

## 5. Tiêu chí nghiệm thu

- [ ] Không còn lỗi mức Blocker hoặc High trên cả 2 repo.
- [ ] Bảng UAT đã điền đủ kết quả.
- [ ] BA xác nhận: `@Nghanle05` — ____/____/______
- [ ] QA xác nhận: `@meo225` — ____/____/______

**Kết luận:** ☐ Đạt, chuyển sang đóng gói và merge `main` · ☐ Chưa đạt, cần sửa và chạy lại các ca chưa đạt
