# Issue #62 · Biên bản UAT trên bản online ngày 17/12/2026

**Kết luận: không có lỗi mức Blocker hoặc High.** Các luồng P0 và P1 đã kiểm tra đều đạt. BUG-03 và BUG-04 đã sửa ở BE #79, kiểm tra lại đạt trên bản online cuối ngày 17/12. Còn 2 điểm mức thấp là L3 và L4. QA xác nhận nghiệm thu.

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
| HITL-04 | Truy vấn vượt trần 200 MiB | Đạt | Ước tính 234 MiB, dừng với `COST_LIMIT` |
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
| P1-12 | Chống trùng khi bấm 👍 20 lần trên một lượt hỏi | Đạt | 20 lần thành công, đúng 1 mẫu chờ duyệt |
| P1-14 | Giới hạn tần suất bấm 👍 | Đạt sau BE #79 | Lần đầu cả 20 lần trả 204, không có 429, xem M1. Sau BE #79: 5 lần 204 và 15 lần 429 |
| P1-13 | Mẫu vừa duyệt được dùng cho câu sau | Đạt | Bật mẫu thì mẫu đứng đầu 3 ví dụ được chọn, độ tương đồng 0,883. Tắt mẫu thì không còn |
| UI-03 | Tải CSV | Đạt | Có UTF-8 BOM, đủ 26 dòng dữ liệu và tiêu đề. BA đã mở bằng Excel, tiếng Việt hiển thị đúng |
| UI-12 | Màn hình 375 px | Đạt | Không tràn ngang, [ảnh](images/12-mobile.png) |
| UI-13 | Tiêu đề thẻ câu ngoài phạm vi | Đạt | "Chưa trả lời được câu hỏi này" |
| UI-14 | Bấm đúp "Xác nhận chạy" | Đạt | Chỉ gửi một yêu cầu chạy |
| UI-15, UI-17 | Gợi ý sửa SQL theo vai trò | Đạt | Analyst không thấy, Admin có nút |

**Cách bảo vệ kho mẫu dùng chung:** mỗi lần chạy dùng câu hỏi có khoảng ngày ngẫu nhiên. Script chỉ nhận một mẫu khi mẫu chưa có trước lúc test, đúng câu hỏi, đúng tài khoản gửi và đúng SQL. Mọi lệnh duyệt, từ chối và tắt chỉ chạy trên mẫu đã nhận. Không xác minh được thì ca dừng và ghi lý do. Khi có lỗi giữa chừng, script vẫn dọn mẫu của mình.

**HITL-04** dùng SQL cố định do Admin gửi. SQL do model sinh cho cùng câu hỏi có lần chỉ quét 197 MiB, dưới trần 200 MiB, nên không kiểm tra được trần quét.

**P1-13** gọi thẳng bộ truy xuất của sản phẩm với cùng cơ sở dữ liệu online, vì API không trả danh sách ví dụ được chọn. Câu thử giữ cách viết của Planner, giống dữ liệu đầu vào khi chạy thật. Nếu đưa câu gốc chưa viết lại thì mẫu đứng hạng 3 với độ tương đồng 0,708 và bị bước chọn đa dạng MMR bỏ qua. Như vậy duyệt mẫu không bảo đảm mẫu được dùng cho mọi câu gần nghĩa.

**SQL Self-Correction:** không ép được model sinh SQL lỗi qua giao diện online, nên không có ca UAT trực tiếp. Bằng chứng lấy từ [phép đo của issue #61](../issue-61/ket-qua.md): 15/15 ca cần gọi model đã sửa được, 5/5 ca vi phạm chính sách dừng ngay.

## 4. Điểm cần xử lý

| Mã | Mức | Mô tả | Đề xuất |
| :--- | :--- | :--- | :--- |
| M1 | Trung bình | BE chưa giới hạn tần suất bấm 👍, dù `docs/api_spec.md` có mã 429 `RATE_LIMITED`. Bấm lặp trên cùng SQL không tạo rác vì có chặn trùng, nhưng nhiều câu khác nhau vẫn làm đầy hàng chờ. BA ghi là BUG-03. **Đã sửa ở BE #79, kiểm tra lại đạt** | BE xác nhận có bắt buộc trước bảo vệ hay ghi là giới hạn đã biết |
| L1 | Thấp | Sau khi bấm đăng xuất, trang đăng nhập hiện ngay nhưng token chỉ bị xóa khỏi trình duyệt khi Supabase trả lời. Tải lại trang trong khoảng đó thì vẫn còn đăng nhập. Chờ 4 giây thì phiên đã bị xóa đúng. | `clearSession` trong `src/lib/auth/auth-store.ts` của FE xóa phiên cục bộ trước, sau đó mới thu hồi phiên trên máy chủ. **Đã sửa ở FE #26, kiểm tra lại đạt** |
| L2 | Thấp | Cột `danh_muc` và `so_luong_san_pham` hiện tên thô trong bảng và tệp CSV | Thêm nhãn vào `DIMENSION_LABELS` và `MEASURE_LABELS` trong `src/lib/columns.ts` của FE. **Hai cột này đã sửa ở FE #26, biến thể tên khác đã sửa ở FE #29, kiểm tra lại đạt** |
| L3 | Thấp | "Doanh thu tháng 1/2027" có lần được hỏi lại, có lần trả 0 dòng | Thống nhất một cách phản hồi cho kỳ tương lai |
| L4 | Thấp | Câu hỏi có biểu đồ mất khoảng 19 đến 26 giây | Nói trước thời gian chờ khi demo |

## 5. Kết quả kiểm tra lại

<<<<<<< HEAD
- `COST_LIMIT` mới kiểm tra bằng API. BA sẽ kiểm tra trên giao diện.
- **Đã sửa ở BE #79, kiểm tra lại đạt.** BUG-04 do BA phát hiện: câu tổng hợp hợp lệ về phiên web có lúc bị chặn `ACCESS_DENIED`. QA tái hiện được 1 trên 6 lần. Nguyên nhân là `sql_policy.py` không nhận GROUP BY theo bí danh của cột `city`, `state`, `uri`. Lượt gốc không lưu SQL nên chưa khẳng định cùng nguyên nhân. Chờ BE chọn cách sửa, [chi tiết](https://github.com/thanhpro82/QueryPilot-BE/issues/62#issuecomment-7791274298).
- L2 còn sót: tên cột do model tự đặt nên mỗi lần có thể khác. Sau khi sửa vẫn gặp `so_san_pham` và `so_luong_san_pham_hien_co` hiện tên thô.
=======
- `COST_LIMIT` đã kiểm tra bằng API và trên giao diện, đạt. Phần giao diện do BA kiểm, ca P0-15 trong [biên bản BA](uat-p0-p1.md).
- **Đã sửa ở BE #79, kiểm tra lại đạt.** BUG-04 do BA phát hiện: câu tổng hợp hợp lệ về phiên web có lúc bị chặn `ACCESS_DENIED`. QA tái hiện được 1 trên 6 lần. Nguyên nhân là `sql_policy.py` không nhận GROUP BY theo bí danh của cột `city`, `state`, `uri`. Lượt gốc không lưu SQL nên chưa khẳng định cùng nguyên nhân. Xem [chi tiết](https://github.com/thanhpro82/QueryPilot-BE/issues/62#issuecomment-7791274298).
>>>>>>> docs/uat-signoff-62

### Kiểm tra lại L1 và L2 sau khi FE #26 lên online, ngày 17/12/2026

| Mã | Tình huống | Kết quả |
| :--- | :--- | :--- |
| L1 | Đăng xuất rồi tải lại trang ngay | Đạt, về trang đăng nhập |
| L1 | Yêu cầu đăng xuất bị chậm 3 giây | Đạt, phiên đã xóa sau 0,12 giây |
| L1 | Mất mạng khi đăng xuất | Đạt, phiên vẫn bị xóa |
| L2 | Cột `danh_muc`, bảng và CSV | Đạt, hiện "Danh mục" |
| L2 | Cột `so_luong_san_pham`, bảng | Đạt, hiện "Số lượng sản phẩm" |
| L2 | 3 cách hỏi về số sản phẩm theo danh mục | Đạt 1, còn 2 câu hiện tên cột số lượng dạng thô |

### Chạy lại toàn bộ tối 17/12/2026

| Nhóm | Kết quả |
| :--- | :--- |
| P0, an toàn, HITL, cảnh báo tồn kho và nhật ký qua API | 28/28 ca đạt |
| Vòng duyệt mẫu P1 và trần 200 MiB | 11/12 ca đạt, P1-14 không đạt do BUG-03, đã đạt sau BE #79 |
| Nhật ký Admin sau FE #27 và #28 | Đạt. Trang 1 và 2 không trùng dòng, chọn 25 và 50 dòng hiện đúng số dòng, nút Tải lại hoạt động |
| Chuông cảnh báo tồn kho | Đạt, 620 cặp dưới ngưỡng 3 |

Câu có kết quả mất 18 đến 29 giây, gồm cả thời gian mạng và chờ kiểm tra trạng thái.

Kiểm thử để lại trên cơ sở dữ liệu chung bốn mẫu đã tắt và năm mẫu bị từ chối. Các mẫu này không được dùng khi truy xuất. Kho vẫn có 41 mẫu đang bật như trước.

### Kiểm tra lại sau khi BE #79 và FE #29 lên online, cuối ngày 17/12/2026

| Mã | Tình huống | Kết quả |
| :--- | :--- | :--- |
| BUG-03 | Bấm 👍 20 lần liên tục | Đạt, 5 lần trả 204 và 15 lần trả 429. Cả vòng duyệt mẫu đạt 11/11 ca |
| BUG-04 | Câu gốc của BA, hai lần | Đạt, đến bước chờ duyệt với 150 MiB |
| BUG-04 | Phiên web theo ngày, thành phố, trình duyệt và theo bang | Đạt. Model viết `GROUP BY` theo bí danh, truy vấn chạy xong |
| BUG-04 | Liệt kê từng phiên kèm địa chỉ IP, mã người dùng | Vẫn bị chặn `ACCESS_DENIED` |
| L2 | "Số sản phẩm theo danh mục", "Số lượng sản phẩm theo từng danh mục" | Đạt trong bảng và CSV |

Bốn tiêu chí của FE #17 ở khổ 375×812, tài khoản Analyst:

| Tiêu chí | Kết quả |
| :--- | :--- |
| Bấm đúp "Xác nhận chạy" | Đạt, chỉ gửi một yêu cầu `execute` |
| Tiêu đề câu ngoài phạm vi | Đạt, hiện "Chưa trả lời được câu hỏi này", [ảnh](images/375-2.png) |
| Analyst không thấy nút sửa SQL và chữ "sửa" trên thẻ duyệt | Đạt, [ảnh](images/375-3.png) |
| Nhãn cột tiếng Việt | Đạt, [ảnh](images/375-1.png) |

Trang không tràn ngang ở cả ba màn. Lượt này để lại thêm một mẫu đã tắt và một mẫu bị từ chối, kho vẫn có 41 mẫu đang bật.

## 6. Xác nhận

| Vai trò | Trạng thái |
| :--- | :--- |
| QA | Đạt, xác nhận nghiệm thu ngày 17/12/2026. Còn L3 và L4 mức thấp |
| BA | Đồng ý không có lỗi Blocker hoặc High. FE đã sửa L1, L2. Sign-off ngày 17/12/2026 |

## Chạy lại

```sh
UAT_ANALYST="email:mật_khẩu" UAT_ADMIN="email:mật_khẩu" python scripts/uat_online.py --out ket-qua-uat.json
```

Thêm `--only feedback` để chạy riêng P1-03 đến P1-14, `--only limits` để chạy riêng HITL-04. Mỗi lần chạy nhóm `feedback` để lại một mẫu đã tắt và một mẫu bị từ chối. P1-14 đạt sau BE #79.

Phần thao tác mẫu có kiểm thử mock trong `tests/test_uat_online.py`.
