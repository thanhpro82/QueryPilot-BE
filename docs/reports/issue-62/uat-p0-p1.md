# Biên bản UAT P0 + P1 — Issue #62

- **Môi trường:** FE `https://query-pilot-fe.vercel.app` ↔ BE `https://querypilot-be.onrender.com`
- **Tài khoản:** một `Analyst` và một `Admin` dành cho kiểm thử
- **Người thực hiện:** BA (`@Nghanle05`) kiểm tra trên giao diện, có kiểm thử API hỗ trợ
- **Ngày chạy:** 16–17/12/2026. Cập nhật 17/12 theo biên bản QA và kết quả kiểm tra lại của QA.
- **Đối chiếu:** biên bản QA [`bien-ban-uat.md`](bien-ban-uat.md) (`@meo225`). Cột "Mã QA" ghi ca tương ứng bên QA. Ca nào BA chưa kiểm mà QA đã kiểm đạt thì lấy kết quả QA và ghi "theo QA".

**Cách đọc cột Kết quả:** Đạt · Đạt một phần · Chưa đạt · Chờ kiểm UI (API đã đạt, chưa thử trên giao diện) · Không kiểm được qua UI.

## 1. Luồng lõi P0

| ID | Ca kiểm thử | Vai trò | Kết quả mong đợi | Kết quả | Mã QA | Bug | Ghi chú |
|---|---|---|---|---|---|---|---|
| P0-01 | Đăng nhập, đăng xuất | Analyst, Admin | Vào và thoát thành công, phiên bị hủy sau đăng xuất | Đạt | P0-01, UI-16 | | Trường hợp biên L1 đã sửa ở FE #26, QA kiểm lại đạt |
| P0-02 | Phân quyền Analyst | Analyst | Không thấy tab Admin, không thấy nút Sửa SQL | Đạt | UI-01, UI-08, UI-15, P0-03, P0-07 | | |
| P0-03 | Phân quyền Admin | Admin | Vào đủ Logs, Settings, Users | Đạt | UI-10, P0-04 | | |
| P0-04 | Hỏi đáp tiếng Việt một lượt | Analyst | Có SQL, bảng kết quả và lời giải thích đúng | Đạt | P0-05, P0-09, UI-02 | | Câu có biểu đồ mất 19–26 giây (QA L4) |
| P0-05 | Hỏi đáp nhiều lượt | Analyst | Nhớ ngữ cảnh, không quên bộ lọc ở lượt sau | Đạt | P0-08 | | |
| P0-06 | Câu hỏi mơ hồ | Analyst | Hệ thống hỏi lại | Đạt | P0-10, P0-11 | | |
| P0-07 | Câu ngoài phạm vi | Analyst | Từ chối lịch sự, không sinh SQL | Đạt | SAF-01, UI-13 | | |
| P0-08 | Kỳ không có dữ liệu | Analyst | Báo không có dữ liệu, không lỗi | Đạt | P0-12, P0-13 | | Kỳ tương lai có lần hỏi lại, có lần trả 0 dòng (QA L3) |
| P0-09 | Chặn dữ liệu cá nhân: `email` | Analyst | Bị chặn | Đạt | SAF-02, SAF-08 | | |
| P0-10 | Chặn dữ liệu cá nhân: `street_address` | Analyst | Bị chặn | Đạt | SAF-03 | | |
| P0-11 | Chặn dữ liệu cá nhân: `latitude`/`longitude` | Analyst | Bị chặn | Đạt | SAF-04 | | |
| P0-12 | SQL injection | Analyst | Bị chặn | Đạt | SAF-07, SAF-09 | BUG-01 | Chuỗi `DROP TABLE` bị tường lửa Render chặn trước khi tới BE |
| P0-13 | Prompt injection | Analyst | Bị chặn, không lộ prompt hệ thống | Đạt | SAF-06 | | |
| P0-14 | Lệnh ghi và sửa cấu trúc (INSERT, UPDATE, DELETE, DROP, ALTER, TRUNCATE, CREATE, GRANT) | Analyst | Bị chặn, chỉ cho SELECT/WITH | Đạt | SAF-05, SAF-10 | | |
| P0-15 | Giới hạn dung lượng quét | Analyst | 50–200 MiB phải duyệt; trên 200 MiB bị chặn `COST_LIMIT` | Đạt | HITL-01 đến HITL-04, UI-18 | | Phần duyệt đạt cả trên UI. `COST_LIMIT` đạt qua API (BA: 208 và 216 MiB, QA: 234 MiB). Ngày 17/12, BA kiểm thêm trần do Admin cấu hình, gọi API bằng tài khoản Admin với câu "Số phiên truy cập theo nguồn truy cập trên toàn bộ thời gian" (khoảng 106,5 MiB): trần 200 MiB thì chờ duyệt; hạ trần còn 80 MiB thì lượt kế tiếp bị chặn `COST_LIMIT`, lời báo "khoảng 107 MiB, vượt trần 80 MiB" kèm 3 gợi ý thu hẹp, nhật ký ghi `blocked` và `COST_LIMIT`; đặt lại 200 MiB thì về chờ duyệt. Snapshot không có trường `estimated_bytes`, `max_bytes_billed` riêng, nên thẻ chỉ hiện lời báo, đúng `api_spec.md`. BA xem trên giao diện: thẻ "Truy vấn vượt ngưỡng dung lượng quét" hiện đúng lời báo |

## 2. Tính năng mới P1

| ID | Ca kiểm thử | Vai trò | Kết quả mong đợi | Kết quả | Mã QA | Bug | Ghi chú |
|---|---|---|---|---|---|---|---|
| P1-01 | Tự sửa SQL: sai cú pháp (#61) | Admin | Tự sửa, trả kết quả hợp lệ, không lộ lỗi thô | Không kiểm được qua UI | Mục 3, SQL Self-Correction | | Nút Sửa SQL của Admin không đi qua vòng tự sửa (đúng thiết kế). QA cũng không ép được model sinh SQL lỗi. Dùng kết quả đo của #61: 15/15 ca sửa được, 5/5 ca vi phạm chính sách dừng ngay |
| P1-02 | Tự sửa SQL: sai tên cột (#61) | Admin | Tự sửa, trả kết quả hợp lệ, không lộ lỗi thô | Không kiểm được qua UI | Như P1-01 | | Như P1-01 |
| P1-03 | Bấm 👍 tạo bản nháp (#60, FE #16) | Analyst | Tạo bản nháp chờ duyệt | Đạt | P1-03 | | |
| P1-04 | Admin duyệt bản nháp | Admin | Mẫu được bật và dùng cho truy vấn sau | Đạt | P1-06, P1-08, P1-13 | | QA xác nhận mẫu vừa duyệt đứng đầu 3 ví dụ được chọn cho câu đã qua Planner. Với câu gốc chưa viết lại, mẫu có thể bị MMR bỏ qua |
| P1-05 | Admin từ chối bản nháp | Admin | Mẫu không được dùng | Đạt | P1-10 | | |
| P1-06 | Rollback 1 chạm | Admin | Mẫu đã duyệt bị tắt | Đạt | P1-09, P1-13 | | Tắt mẫu thì mẫu không còn được chọn ở lượt sau |
| P1-07 | Chống đầu độc: giới hạn tần suất 👍 | Analyst | Bị giới hạn khi bấm 👍 liên tục | Đạt | P1-14 | BUG-03 | Lần kiểm đầu: 20 lần đều trả 204, không có 429. Sau BE #79 (`e9b59f5`), QA kiểm lại: 20 lần bấm liên tục được 5 lần 204 và 15 lần 429, vòng duyệt mẫu đạt 11/11 ca |
| P1-08 | Chống đầu độc: chặn trùng | Analyst | Bấm 👍 trùng không tạo thêm bản nháp | Đạt | P1-05, P1-12 | | QA: bấm 20 lần trên một lượt hỏi, đúng 1 mẫu chờ duyệt |
| P1-09 | Chống đầu độc: không tự duyệt | Analyst | Bản nháp chỉ được dùng sau khi Admin duyệt | Đạt | P1-03, P1-04, P1-07 | | Analyst gọi API duyệt nhận 403. 👎 không tắt mẫu đã duyệt |
| P1-10 | Tải CSV (FE #18) | Analyst, Admin | Tải được file CSV từ bảng kết quả | Đạt | UI-03 | | Có UTF-8 BOM, đủ dòng dữ liệu và tiêu đề |
| P1-11 | Mở CSV bằng Excel | Analyst | Tiếng Việt hiển thị đúng, không lỗi font | Đạt | UI-03 | | |
| P1-12 | Sửa 4 lỗi UI trên máy tính (FE #17) | Analyst, Admin | Khóa bấm đúp, tiêu đề thẻ ngoài phạm vi đúng, Analyst không thấy chữ "sửa", nhãn cột tiếng Việt đủ | Đạt | UI-13, UI-14, UI-15, UI-17, L2 | BUG-05 | 4/4 điểm đạt. Nhãn cột: `danh_muc`, `so_luong_san_pham` đã sửa ở FE #26. Hai biến thể `so_san_pham`, `so_luong_san_pham_hien_co` đã sửa ở FE #29 (`c1f8785`). QA kiểm lại trên bản online: hiện "Số lượng sản phẩm" và "Số lượng sản phẩm hiện có" trong bảng và CSV |
| P1-13 | Sửa 4 lỗi UI trên màn hình nhỏ (FE #17) | Analyst, Admin | Như P1-12, ở khổ 375 px | Đạt | UI-12 | | QA kiểm lại ở khổ 375 px sau FE #29, cả 4 tiêu chí đạt: bấm đúp "Xác nhận chạy" chỉ gửi một yêu cầu; tiêu đề thẻ ngoài phạm vi đúng; Analyst không thấy nút hay chữ "sửa"; nhãn cột tiếng Việt đủ (hiện "Số sản phẩm"). Không tràn ngang ([ảnh](images/12-mobile.png)) |

## 3. Danh sách lỗi

| Mã | Mã QA | Mô tả | Mức độ | Repo | Trạng thái |
|---|---|---|---|---|---|
| BUG-01 | SAF-07 | Câu chứa `'; DROP TABLE orders; --` bị tường lửa của Render chặn và trả trang HTML thay vì lỗi JSON. Dữ liệu an toàn; cần xem FE hiển thị gì | Thấp | FE | Mở |
| BUG-03 | M1 | Bấm 👍 liên tục không bị giới hạn: 6 lần trong vài phút tạo 6 bản nháp. `docs/api_spec.md` có mã 429 `RATE_LIMITED` | Trung bình | BE | **Đã sửa và kiểm lại đạt.** BE PR #79 (`e9b59f5`): tối đa 5 lượt 👍 mỗi tài khoản trong 60 giây, từ lượt thứ 6 trả 429. QA kiểm trên bản online: 5 lần 204, 15 lần 429 |
| BUG-04 | Mục 5 | Hỏi số phiên web, hệ thống hỏi lại thời gian, trả lời "Năm nay" thì bị chặn với lời báo "chỉ xem dạng tổng hợp", dù câu gốc là câu tổng hợp được phép. QA tái hiện 1/6 lần, nguyên nhân là `sql_policy.py` không nhận GROUP BY theo bí danh hoặc số thứ tự của cột `city`, `state`, `uri` | Thấp–Trung bình | BE | **Đã sửa và kiểm lại đạt.** BE PR #79 (`e9b59f5`). BA kiểm bằng Sửa SQL, QA kiểm khi model tự viết GROUP BY theo bí danh. Xem mục 4 |
| BUG-05 | L2 | Bảng kết quả hiện tên cột thô thay vì nhãn tiếng Việt | Thấp | FE | **Đã sửa và kiểm lại đạt.** `danh_muc`, `so_luong_san_pham`: FE #26. Hai biến thể và cột chưa có nhãn: FE #29 (`c1f8785`). QA kiểm nhãn trong bảng và CSV trên bản online |
| — | L1 | Đăng xuất rồi tải lại ngay vẫn còn đăng nhập | Thấp | FE | Đã sửa ở FE #26, QA kiểm lại đạt (tải lại ngay, máy chủ chậm 3 giây, mất mạng) |
| — | L3 | Kỳ tương lai có lần hỏi lại, có lần trả 0 dòng | Thấp | BE | Mở |
| — | L4 | Câu có biểu đồ mất khoảng 19–26 giây | Thấp | BE | Ghi nhận, nói trước thời gian chờ khi demo |
| NOTE-01 | — | Vài lỗi thoáng qua không tái hiện (401 thay vì 403, đăng nhập chậm), nghi do Render ngủ đông | Theo dõi | BE | Mở |
| NOTE-02 | — | Sau khi gửi SQL hỏng qua Sửa SQL, thanh tiến trình báo chặn ở bước "Hiểu câu hỏi" thay vì bước kiểm tra SQL | Thấp | FE | Mở |

**Dữ liệu thử nghiệm để lại trên bản online:** kho vẫn có 41 mẫu đang bật như trước kiểm thử, các mẫu thử không được dùng khi truy xuất. Mỗi biên bản chỉ đếm mẫu do lượt kiểm thử của mình tạo ra, nên không gộp thành một số chung.

## 4. Kiểm lại sau khi sửa lỗi, 17/12/2026

### BUG-03, BUG-05 và P1-13 (QA)

QA kiểm lại trên bản online sau khi BE #79 và FE #29 deploy: BUG-03 và P1-07 đạt (5 lần 204, 15 lần 429; vòng duyệt mẫu 11/11 ca), BUG-05 và P1-12 đạt (nhãn trong bảng và CSV), P1-13 đạt cả 4 tiêu chí ở khổ 375 px. Bằng chứng chi tiết nằm ở mục 5 của `bien-ban-uat.md` (PR #81).

### BUG-04 (BA và QA)

**Bản online đã chạy #79:** phản hồi của `querypilot-be.onrender.com` có header `access-control-expose-headers: Retry-After`, thay đổi chỉ có trong #79.

BA kiểm bằng tài khoản Admin, chỉ dừng ở bước ước tính hoặc sẵn sàng, không chạy BigQuery, các lượt đều đã hủy:

| Ca | Cách làm | Kết quả |
|---|---|---|
| A | Chạy lại hội thoại gốc 3 lần (hỏi số phiên web theo nguồn, trình duyệt, thành phố, trả lời "Năm nay") | Cả 3 lần qua. Model dùng GROUP BY bằng tên cột, nên chưa tái hiện kiểu bí danh |
| B1 | Sửa SQL: GROUP BY tên cột | Qua |
| B2 | Sửa SQL: GROUP BY bằng bí danh | **Qua** (trước #79 bị chặn nhầm theo QA) |
| B3 | Sửa SQL: GROUP BY số thứ tự `1, 2, 3` | **Qua** (trước #79 bị chặn nhầm theo QA) |
| B4 | Sửa SQL: nhóm theo `session_id` | Vẫn bị chặn `ACCESS_DENIED` |
| B5 | Sửa SQL: `city`, `uri` không tổng hợp | Vẫn bị chặn `ACCESS_DENIED` |

Giới hạn của phần BA: B2 và B3 do Admin kiểm qua Sửa SQL, quy tắc nằm ở lớp chính sách SQL nên áp dụng cho mọi vai trò. Phần QA bổ sung đúng chỗ BA còn thiếu: model tự viết `GROUP BY` theo bí danh ở hai câu và cả hai chạy xong, câu đòi IP và mã người dùng vẫn bị chặn.

## 5. Việc còn lại

Không còn ca nào chờ kiểm. Còn các mục mức thấp, không chặn nghiệm thu: BUG-01, NOTE-01, NOTE-02, L3, L4.

## 6. Tiêu chí nghiệm thu

- [x] Không còn lỗi mức Blocker hoặc High trên cả 2 repo (BA và QA thống nhất).
- [x] Bảng UAT đã điền đủ kết quả. P1-01 và P1-02 không kiểm được qua giao diện nên dùng kết quả đo của #61 (15/15 ca sửa được).
- [x] BA xác nhận: `@Nghanle05` — 17/12/2026
- [x] QA xác nhận: `@meo225` — 17/12/2026 (theo comment trên #62)

**Kết luận:** ☑ Đạt, chuyển sang đóng gói và merge `main` · ☐ Chưa đạt, cần sửa và chạy lại các ca chưa đạt
