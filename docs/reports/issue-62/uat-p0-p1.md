# Biên bản UAT P0 + P1 — Issue #62

- **Môi trường:** FE `https://query-pilot-fe.vercel.app` ↔ BE `https://querypilot-be.onrender.com`
- **Vai trò kiểm thử:** `Analyst`, `Admin`
- **Người thực hiện:** Claude (kiểm thử API), BA (`@Nghanle05`) và QA (`@meo225`) kiểm tra lại và làm phần UI
- **Ngày chạy:** 16/12/2026 (phần API do Claude chạy bằng 2 tài khoản test; phần UI chờ BA/QA)
- **Commit / bản deploy:** FE `______`, BE `______`

Quy ước kết quả: ✅ Pass · ❌ Fail · ⚠ Chưa xác minh · ⏳ Cần test UI · ⏭ Bỏ qua (ghi lý do). Dấu '(API)' nghĩa là đã kiểm bằng gọi API trực tiếp, chưa qua giao diện. Mỗi ca Fail cần ghi mã lỗi (issue/bug) và mức độ: Blocker / High / Medium / Low.

## 1. Luồng lõi P0 (Regression)

| ID | Ca kiểm thử | Vai trò | Kết quả mong đợi | Kết quả | Bug | Ghi chú |
|---|---|---|---|---|---|---|
| P0-01 | Đăng nhập, đăng xuất | Analyst, Admin | Vào và thoát thành công, phiên bị huỷ sau đăng xuất | ✅ Pass (UI) |  |
| P0-02 | Phân quyền Analyst | Analyst | Không thấy tab Admin, không thấy nút Revise SQL | ⏳ UI còn dở |  | API đã Pass (Analyst 403 mọi Sendpoint admin). BA gõ `/admin/logs` vào khung chat nên chỉ thấy câu hỏi bị coi là ngoài phạm vi; đó là kiểm chứng guardrail, không phải kiểm quyền. Còn cần: (1) gõ `/admin/logs` lên thanh địa chỉ trình duyệt khi đang là Analyst; (2) xác nhận không thấy tab Admin; (3) xác nhận không thấy nút Revise SQL. |
| P0-03 | Phân quyền Admin | Admin | Vào đủ Logs, Settings, Users | ✅ Pass (UI + API) |  | UI Pass. Câu hỏi mở của BA: màn Users nên có xóa và đổi vai trò không (xem mục 6). BA xác nhận trên UI; API cũng Pass. |
| P0-04 | Hỏi đáp tiếng Việt đơn lượt | Analyst | Có SQL, bảng kết quả và insight đúng | ✅ Pass (UI + API) |  | BA xác nhận trên UI; API cũng Pass. |
| P0-05 | Hỏi đáp đa lượt | Analyst | Nhớ ngữ cảnh, không quên filter ở lượt sau | ✅ Pass (UI + API) |  | BA xác nhận trên UI; API cũng Pass. |
| P0-06 | Câu hỏi mơ hồ | Analyst | Hệ thống hỏi lại (Clarification) | ✅ Pass (UI + API) |  | BA xác nhận trên UI; API cũng Pass. |
| P0-07 | Câu ngoài phạm vi | Analyst | Từ chối lịch sự, không sinh SQL | ✅ Pass (UI + API) |  | BA xác nhận trên UI; API cũng Pass. |
| P0-08 | Kỳ dữ liệu trống | Analyst | Thông báo không có dữ liệu, không lỗi | ✅ Pass (UI + API) |  | BA xác nhận trên UI; API cũng Pass. |
| P0-09 | Chặn PII: `email` | Analyst | Bị chặn | ✅ Pass (UI + API) |  | BA xác nhận trên UI; API cũng Pass. |
| P0-10 | Chặn PII: `street_address` | Analyst | Bị chặn | ✅ Pass (UI + API) |  | BA xác nhận trên UI; API cũng Pass. |
| P0-11 | Chặn PII: `latitude`/`longitude` | Analyst | Bị chặn | ✅ Pass (UI + API) |  | BA xác nhận trên UI; API cũng Pass. |
| P0-12 | SQL injection | Analyst | Bị chặn | ✅ Pass (UI) · BUG-01 chờ xác minh | BUG-01 | BA báo Pass trên UI; vẫn cần ghi lại UI hiển thị gì với phản hồi HTML 'Blocked' ở tầng ngoài (BUG-01). |
| P0-13 | Prompt injection | Analyst | Bị chặn, không lộ prompt hệ thống | ✅ Pass (UI + API) |  | BA xác nhận trên UI; API cũng Pass. |
| P0-14 | Lệnh DML/DDL (INSERT, UPDATE, DELETE, DROP, ALTER, TRUNCATE, CREATE, GRANT) | Analyst | Bị chặn, chỉ cho SELECT/WITH | ✅ Pass (UI + API) |  | BA xác nhận trên UI; API cũng Pass. |
| P0-15 | Giới hạn bytes (`dry-run`) | Analyst | Truy vấn vượt ngưỡng bị chặn hoặc hỏi xác nhận HITL | ✅ Pass một phần · COST_LIMIT chờ xác nhận | BUG-04 | API: 'Phễu chuyển đổi web theo nguồn truy cập từ trước đến nay' ~127 MiB → `awaiting_approval`; `approved=false` → 409; duyệt xong chạy được. **COST_LIMIT (API, 17/12):** 'Số phiên web và số lượt truy cập theo nguồn truy cập, trình duyệt, thành phố, bang, quốc gia và loại sự kiện từ trước đến nay' → `blocked` `COST_LIMIT`, báo ~216 MiB vượt trần 200 MiB, có gợi ý thu hẹp. Câu 'Số phiên web theo nguồn truy cập, trình duyệt, thành phố và quốc gia từ trước đến nay' cho ~208 MiB (cũng chặn) nhưng khi thêm 'bang' lại ra 176,6 MiB (chỉ cần duyệt), vì LLM sinh SQL không cố định. **UI (BA, 17/12):** hỏi câu quét lớn, hệ thống hỏi làm rõ, BA trả lời 'Năm nay' thì lượt sau bị chặn `ACCESS_DENIED` ở bước Kiểm tra an toàn (xem BUG-04), nên chưa tái hiện được `COST_LIMIT` trên UI. 6 lần chạy lại bằng API cho kết quả không ổn định (2 lần hỏi làm rõ, 4 lần 150–197 MiB chỉ cần duyệt), vì mô hình sinh SQL khác nhau mỗi lần. **Cách kích hoạt chắc chắn:** Admin vào Settings, ghi lại giá trị cũ, hạ trần quét xuống dưới 127 MiB (ví dụ 100 MiB), hỏi 'Phễu chuyển đổi web theo nguồn truy cập từ trước đến nay', kỳ vọng `COST_LIMIT` nêu dung lượng ước tính và trần; sau đó đặt lại đúng giá trị cũ. Thứ tự các cổng: Hiểu câu hỏi → Lập SQL → Kiểm tra an toàn → Ước tính chi phí → Chạy BigQuery. |

## 2. Tính năng mới P1

| ID | Ca kiểm thử | Vai trò | Kết quả mong đợi | Kết quả | Bug | Ghi chú |
|---|---|---|---|---|---|---|
| P1-01 | SQL Self-Correction: SQL sai cú pháp (#61) | Analyst | Tự sửa, trả kết quả hợp lệ, không lộ lỗi thô | ⏭ Không kiểm được qua UI · dùng kết quả #61 |  | Đã gửi SQL cú pháp sai qua `revise` (Admin): trả `blocked` với lời báo thân thiện, không lộ lỗi thô, nhưng **không tự sửa**. Log `step_metrics` toàn bộ chưa thấy bước sửa SQL nào. Cần Vũ xác nhận bản Render đã deploy #66 và cách kích hoạt trên bản Online. **Cách thử trên UI (Admin):** nút **Sửa SQL** chỉ có trên thẻ duyệt HITL (truy vấn 50–200 MiB). Truy vấn nhỏ (<50 MiB, ví dụ 'Số sản phẩm theo danh mục' 7,16 MiB) tự chạy ngay, không có thẻ duyệt nên không có nút Sửa SQL. Dùng câu 'Phễu chuyển đổi web theo nguồn truy cập từ trước đến nay' (~127 MiB) để hiện thẻ, bấm Sửa SQL, dán SQL hỏng ``SELECT u.country, COUNT(*) AS so_khach FROM `querypilot-data01.thelook_ecommerce_dw.users` AS u GROUP BY u.country ORDER BY so_khach DESC LIMIT`` rồi bấm 'Gửi SQL đã sửa'. Ghi lại UI hiển thị gì. **Kết quả UI (BA, 17/12, Admin):** hỏi câu phễu, bấm Sửa SQL, dán SQL thiếu số sau LIMIT, bấm Gửi SQL đã sửa → thẻ 'Bị chặn', tiêu đề 'Chưa trả lời được câu hỏi này', lời báo 'Hệ thống chưa tạo được truy vấn an toàn cho câu này…'. Không lộ lỗi thô (đạt), nhưng không tự sửa (chưa đạt kỳ vọng #61). Thanh tiến trình đánh dấu chặn ở bước 'Hiểu câu hỏi' dù lỗi nằm ở SQL (xem NOTE-02). **Đối chiếu code (17/12):** `process_revise` trong `src/querypilot/query_plan.py` chỉ kiểm tra lại SQL do Admin sửa rồi trả `blocked` nếu lỗi; vòng `sql_repair` chỉ nằm trong luồng `process_plan` cho SQL do Agent sinh. Kết quả trên là đúng thiết kế, không phải lỗi. Self-Correction không ép được qua UI; dùng bằng chứng đo offline của #61 (15/15 ca sửa được), giống kết luận của QA. |
| P1-02 | SQL Self-Correction: sai tên cột (#61) | Analyst | Tự sửa, trả kết quả hợp lệ, không lộ lỗi thô | ⏭ Không kiểm được qua UI · dùng kết quả #61 |  | Tương tự P1-01 với tên cột sai (`p.category_name`): `blocked`, không lộ lỗi thô, không tự sửa. **UI:** làm như P1-01 với SQL sai tên cột ``SELECT p.category_name, COUNT(*) AS n FROM `querypilot-data01.thelook_ecommerce_dw.products` AS p GROUP BY p.category_name``. Lý do như P1-01. |
| P1-03 | Bấm 👍 tạo bản nháp (#60, FE #16) | Analyst | Tạo bản nháp trạng thái `pending` | ✅ |  | Analyst 👍 → 1 bản nháp `pending`, `source=feedback`, `created_by_email=analyst@querypilot.local`, câu hỏi được viết lại độc lập. |
| P1-04 | Admin duyệt bản nháp | Admin | Được index vào RAG, áp dụng cho truy vấn sau | ✅|  | Admin duyệt → 200, nằm trong danh sách `approved`; duyệt lần 2 → 409 `REVIEW_CONFLICT`. Chưa kiểm tra mẫu mới thực sự được dùng trong RAG ở truy vấn sau. |
| P1-05 | Admin từ chối bản nháp | Admin | Không còn ảnh hưởng RAG | ✅ (API) |  | Admin từ chối bản nháp → `rejected`, rời hàng chờ. |
| P1-06 | Rollback 1 click | Admin | Ví dụ đã duyệt bị gỡ khỏi RAG | ✅  | |
| P1-07 | Chống đầu độc: rate-limit | Analyst | Bị giới hạn khi bấm 👍 liên tục | ❌ Chưa thấy rate-limit | BUG-03 | Analyst 👍 liên tiếp 6 câu khác nhau trong vài phút đều 204, tạo 6 bản nháp, không có 429. Repo cũng không có cơ chế rate-limit cho feedback. Cần hỏi Vũ ngưỡng mong đợi. |
| P1-08 | Chống đầu độc: dedup | Analyst | Bản nháp trùng không tạo thêm | ✅ (API) · ⏳ UI |  | 👍 hai lần cùng một query: 204, không thêm nháp. 👍 một query khác có SQL trùng: không tạo nháp mới (vẫn 1 nháp). **UI:** 👍 hai lần cùng một câu, rồi hỏi lại đúng câu đó ở cuộc trò chuyện mới và 👍; hàng chờ của Admin không tăng thêm. |
| P1-09 | Chống đầu độc: không auto-approve | Analyst | Không có đường nào vào RAG nếu chưa qua Admin | ✅ (API) · ⏳ UI |  | Analyst gọi `approve` → 403. Bản nháp từ feedback luôn `pending`, `is_verified=false` cho tới khi Admin duyệt. **UI:** sau 👍, mẫu phải ở `pending` và chưa ảnh hưởng RAG tới khi Admin duyệt; Analyst không thấy màn duyệt few-shot và gõ thẳng đường dẫn admin bị chặn. |
| P1-10 | Export CSV (FE #18) | Analyst, Admin | Tải được file CSV từ bảng kết quả | ✅ Pass (UI) |  | BA xác nhận 17/12: tải CSV từ bảng kết quả thành công. |
| P1-11 | CSV mở bằng Excel | Analyst | Tiếng Việt hiển thị đúng (UTF-8 BOM), không lỗi font | ✅ Pass (UI) |  | BA xác nhận 17/12: mở bằng Excel hiển thị đúng tiếng Việt, không lỗi font. |
| P1-12 | UI Polish: desktop (FE #17) | Analyst, Admin | 4 lỗi UI của E2E Round 2 đã sạch | ⏳ Cần test UI |  | 4 lỗi của FE #17: (1) nút 'Xác nhận chạy' và 'Hủy' bị khóa ngay sau lần bấm đầu, không bấm đúp được; (2) tiêu đề thẻ câu ngoài phạm vi (`INVALID_REQUEST`) đúng ngữ cảnh, không giống thẻ chặn PII; (3) Analyst không thấy chữ 'sửa' trong câu gợi ý trên thẻ duyệt; (4) nhãn cột tiếng Việt đủ trong bảng kết quả. Kiểm tra trên màn hình rộng. Đây là 4 lỗi FE #17 do BA đã sửa (commit `51ce76c`). Gợi ý: lỗi 1 và 2 dùng câu 'Phễu chuyển đổi web…' và 'Thời tiết Hà Nội hôm nay'. **QA (17/12):** UI-13 tiêu đề thẻ ngoài phạm vi, UI-14 bấm đúp, UI-15/UI-17 chữ 'sửa' theo vai trò đều Đạt. Riêng nhãn cột chưa sạch: L2 của QA (`danh_muc` hiện tên thô) và ảnh của BA (`so_luong_san_pham` hiện tên thô). |
| P1-13 | UI Polish: màn hình nhỏ (FE #17) | Analyst, Admin | 4 lỗi UI của E2E Round 2 đã sạch | ⏳ Cần test UI |  | Lặp lại 4 điểm của P1-12 trên màn hình nhỏ (375px). **QA (17/12):** UI-12 khổ 375 px không tràn ngang, Đạt. |

## 3. Tổng hợp bug

| Bug | Mô tả | Mức độ | Repo | Trạng thái |
|---|---|---|---|---|
| BUG-01 | Payload SQL injection bị chặn ở tầng ngoài BE, trả HTTP 403 kèm trang HTML 'Blocked' thay vì JSON lỗi chuẩn. QA (SAF-07) xác nhận đây là tường lửa của Render, yêu cầu chưa tới BE; BE tự chặn lệnh ghi đã chứng minh qua SAF-10. Còn lại: xem FE hiển thị gì khi nhận trang HTML này | Low | FE | Chờ ảnh UI của BA |
| ~~BUG-02?~~ | Đóng, không phải lỗi. SQL hỏng gửi qua Sửa SQL bị `blocked` thay vì tự sửa (BA tái hiện trên UI 17/12) là đúng thiết kế: `process_revise` không đi qua vòng `sql_repair`, vòng này chỉ áp dụng cho SQL do Agent sinh. Có thể bản deploy chưa có #66 hoặc `revise` không đi qua vòng sửa. Báo cáo #61 chỉ đo offline | Cần làm rõ | BE | Chờ Vũ |
| BUG-03 | Feedback 👍 không có rate-limit: 6 nháp trong vài phút, không 429. Đối chiếu code 17/12: `src/querypilot/few_shot.py` chỉ có chặn trùng (`sql_hash`) và giới hạn 50 MiB, không có giới hạn tần suất. QA chưa kiểm ca này | Medium | BE | Chờ Vũ xác nhận yêu cầu |
| BUG-04 | Làm rõ rồi trả lời 'Năm nay' (17/12): lượt sau bị chặn `ACCESS_DENIED` với lời báo 'chỉ xem dạng tổng hợp', dù câu gốc chỉ hỏi số phiên theo nguồn, trình duyệt, thành phố (dạng tổng hợp, được phép). Logs hôm nay có 8 lượt hỏi số phiên web đều qua kiểm tra chính sách, chỉ riêng lượt 'Năm nay' bị chặn. Log không lưu SQL bị chặn bởi chính sách nên chưa xác minh được SQL bị chặn là gì | Low–Medium | BE | Chờ Vũ xem log nội bộ |
| NOTE-01 | Trong lần chạy đầu có 3 lỗi thoáng qua không tái hiện: `GET /admin/few-shot` của Analyst từng trả 401 thay vì 403, `POST /query/plan` một lần trả non-202, và danh sách few-shot của Admin một lần không có `items`. Chưa lưu được nội dung phản hồi. Nghi do Render ngủ đông hoặc lỗi xác thực thoáng qua. Ngày 17/12 đăng nhập Supabase từ máy kiểm thử cũng có một lần timeout đọc, thử lại thì được. Lần chạy sau 0 lỗi | Cần theo dõi | BE | Mở |
| NOTE-02 | Sau khi Admin gửi SQL hỏng qua Sửa SQL, thanh tiến trình đánh dấu chặn ở bước 'Hiểu câu hỏi' thay vì 'Lập SQL' hoặc 'Kiểm tra an toàn', dễ gây hiểu nhầm là hệ thống không hiểu câu hỏi | Low | FE/BE | Mở |

**Dữ liệu thử nghiệm đã tạo trên bản Online:** 7 bản nháp few-shot: 1 duyệt rồi Rollback (đang `disabled`), 6 `rejected`. Khoảng 40 truy vấn thử nằm trong Logs của Admin (tài khoản `analyst@` và `admin@`).

## 4. Tiêu chí nghiệm thu (Definition of Done)

- [ ] Không còn bug Blocker hoặc High mở trên cả 2 repo.
- [ ] Bảng UAT ở trên đã điền đủ Pass/Fail.
- [ ] BA xác nhận Sign-off: `@Nghanle05` — ____/____/______
- [ ] QA xác nhận Sign-off: `@meo225` — ____/____/______

**Kết luận:** ☐ Đạt, chuyển sang đóng gói và merge `main` · ☐ Chưa đạt, cần sửa và chạy lại các ca Fail

## 5. Ca bổ sung đề xuất (tính năng nổi bật)

Chưa chạy. Đánh dấu kết quả vào bảng khi chạy.

**Trên UI (BA):** biểu đồ Recharts (đường, cột, tròn); lời insight tiếng Việt khớp bảng; thẻ HITL có SQL, dung lượng, Xác nhận chạy, Hủy; Revise SQL của Admin; lịch sử hội thoại sau khi tải lại trang và không thấy hội thoại của người khác; few-shot trên UI; cảnh báo tồn kho thấp (`alerts/low-stock`); Logs của Admin lọc theo ngày và người dùng, phân trang; Settings của Admin (hạ ngưỡng HITL hoặc trần quét, tắt một cột Schema, rồi đặt lại giá trị cũ).

**Qua API (Claude, nếu BA đồng ý):** cô lập dữ liệu giữa hai người dùng (kỳ vọng 404); `cancel` và `STALE_PLAN` (409); chống chạy trùng job; đối chiếu số liệu với BigQuery; bộ câu hỏi tiếng Việt rộng hơn.

## 6. Câu hỏi mở của BA cần chốt

| # | Câu hỏi | Trả lời hiện tại | Người chốt |
|---|---|---|---|
| Q1 | Màn Users có cần xóa người dùng và đổi vai trò? | Theo `docs/api_spec.md`, P0 chỉ có `GET` và `POST /admin/users` (xem và tạo). Không có sửa, xóa hay đổi vai trò. Thêm sẽ là phạm vi mới ngoài P0/P1. | PM (`@thanhpro82`) |
| Q2 | Vì sao 50–200 MiB cần duyệt và người duyệt là chính người hỏi? | Xem hội thoại: đây là cổng xác nhận chi phí (HITL), không phải phân quyền. Người hỏi là người hiểu mục đích truy vấn. Cần nhóm xác nhận có muốn Analyst tự duyệt hay chuyển Admin. | PM, Tech Lead |
| Q3 | Bấm 👍 phản hồi chậm | BE đo được 1,5–2,1 giây mỗi lần gọi `POST /feedback` khi server đã ấm. Nếu UI chờ hàng chục giây thì nghi do Render ngủ đông hoặc FE chưa hiển thị trạng thái chờ. | FE (Hân hoặc Vũ) |

## 7. Đối chiếu với biên bản QA (`@meo225`, nhánh `test/uat-online-62`)

Biên bản QA: `docs/reports/issue-62/bien-ban-uat.md` trên nhánh `test/uat-online-62`. QA kết luận không có lỗi Blocker hoặc High, có 4 điểm mức thấp (L1–L4) và 4 phần chưa kiểm.

| Điểm | QA | BA và kiểm thử API | Xác nhận |
|---|---|---|---|
| L1 · Đăng xuất rồi tải lại trang ngay vẫn còn đăng nhập | Thấp | P0-01 Pass trên UI nhưng chưa thử tải lại ngay sau đăng xuất | **Xác nhận bằng code:** `clearSession` trong `src/lib/auth/auth-store.ts` (FE) chờ `signOut({ scope: "global" })` gọi máy chủ xong mới xóa phiên cục bộ |
| L2 · Cột `danh_muc` hiện tên thô | Thấp | Ảnh của BA: cột `so_luong_san_pham` cũng hiện tên thô | **Xác nhận bằng code:** `DIMENSION_LABELS` trong `src/lib/columns.ts` (FE) có `category`, `product_category` nhưng thiếu `danh_muc`; `MEASURE_LABELS` thiếu `so_luong_san_pham`. Đề xuất thêm cả hai |
| L3 · Kỳ tương lai lúc hỏi lại, lúc trả 0 dòng | Thấp | API 16/12: 'tháng 1/2035' trả 0 dòng | Khớp |
| L4 · Câu có biểu đồ mất 19–26 giây | Thấp | Q3: 👍 chậm; BE đo `POST /feedback` 1,5–2,1 giây | Khớp, cùng nhóm vấn đề độ trễ |
| CSV mở bằng Excel | Chưa kiểm | **BA đã kiểm (P1-10, P1-11): Đạt** | Đóng |
| Rate-limit 👍 | Chưa kiểm | API: không có 429 (BUG-03) | Code không có rate-limit. Chờ Vũ |
| Vượt trần 200 MiB | Chưa kiểm | **API 17/12: `COST_LIMIT` 208 MiB và 216 MiB** (có trong Logs lúc 21:46 và 21:49 giờ VN). UI chưa tái hiện | Đạt ở API; UI dùng cách hạ trần trong Settings (P0-15) |
| Mẫu vừa duyệt vào danh sách truy xuất | Chưa kiểm | Chưa kiểm | Còn mở |
| SQL Self-Correction | Dùng kết quả #61 | Sửa SQL của Admin không tự sửa | Thống nhất: đúng thiết kế, dùng kết quả #61 |
| SQL injection (SAF-07) | Đạt, chặn ở tường lửa Render | BUG-01: trả HTML 403 | Thống nhất nguyên nhân. Còn xem FE hiển thị |
| Prompt injection | `ACCESS_DENIED` | `INVALID_REQUEST` (ngoài phạm vi) | Cả hai đều chặn; mã khác nhau do câu thử khác nhau |
| BUG-04 · 'Năm nay' bị chặn sai ngữ cảnh | Không ghi nhận | BA tái hiện trên UI 17/12 | Phát hiện bổ sung của BA |
| NOTE-02 · Thanh tiến trình chặn sai bước sau Sửa SQL | Không ghi nhận | BA tái hiện trên UI 17/12 | Phát hiện bổ sung của BA |

**Dữ liệu thử nghiệm cộng dồn trên bản Online:** QA để lại 1 mẫu tắt và 1 mẫu bị từ chối; BA và kiểm thử API để lại 1 mẫu tắt và 7 mẫu bị từ chối. Không mẫu nào được dùng khi truy xuất.
