# 🧩 User Stories & Acceptance Criteria — QueryPilot (`DATA-01`)

- **Phiên bản:** `v1.1` (`08/12/2026`) — đồng bộ BE #18: hỏi lại tối đa 2 vòng (US-05, US-06), lời diễn giải có bản dự phòng (US-09), quy tắc biểu đồ (US-08); sửa điểm lệch cũ (US-11, US-15, US-21, US-22, US-24, §6)
- **Phiên bản trước:** `v1.0` (`04/12/2026`)
- **Phụ trách:** **Hân** (`@Nghanle05` — Business Analyst + Frontend Dev)
- **Liên kết Issue:** [`QueryPilot-BE#2`](https://github.com/thanhpro82/QueryPilot-BE/issues/2)
- **Căn cứ:** [`PRD.md`](PRD.md) (§2 Mục tiêu, §3 Vai trò, §4 Phạm vi P0/P1, §5 Nghiệm thu) · [`api_spec.md`](api_spec.md) · [`safety_and_hitl.md`](safety_and_hitl.md) · [`data_model.md`](data_model.md)
- **Tài liệu cùng bộ:** [`user_journey.md`](user_journey.md) (Luồng 1–5) · [`business_glossary.md`](business_glossary.md) (chỉ số `M..`, quyết định `D-..`)
- **Đối tượng sử dụng:** Mai (QA — lấy Acceptance Criteria làm ca kiểm thử), Hân & Vũ (phạm vi cài đặt FE/BE), Thành (nghiệm thu UAT & theo dõi trên GitHub Project `#6`).

---

## 1. Quy ước

- **Mẫu story:** *Là* `<vai trò>`, *tôi muốn* `<hành động>`, *để* `<giá trị nghiệp vụ>`.
- **Acceptance Criteria (AC):** viết theo **Given / When / Then**, mỗi AC kiểm chứng được bằng một ca kiểm thử. Con số, trạng thái và mã lỗi trong AC lấy đúng từ tài liệu căn cứ.
- **Ưu tiên:** **P0** = Cơ bản, bắt buộc chạy ổn định trước `14/12/2026` · **P1** = Nâng cao, `14/12 → 18/12/2026` (PRD §4; Sprint 3 bắt đầu `15/12` theo `delivery_plan.md`).
- **Ngưỡng dry-run** (`safety_and_hitl.md`): `0 – 52.428.799` byte → chạy thẳng (`ready`) · `52.428.800 – 209.715.200` byte → bắt buộc duyệt (`awaiting_approval`) · từ `209.715.201` byte → chặn (`blocked`). Trong tài liệu viết gọn là **50 MiB** và **200 MiB**.
- **Vai trò:** `analyst` và `admin` (giá trị `role` trong `GET /auth/me`). Mọi quyền của `analyst` thì `admin` cũng có (PRD §3).

---

## 2. Tổng quan Epic

| Epic | Tên Epic | Vai trò | Story | Ưu tiên | Luồng liên quan |
| :--- | :--- | :--- | :--- | :---: | :--- |
| **E1** | Đăng nhập & Phân quyền | Analyst, Admin | US-01, US-02 | P0 | Luồng 1, 5 |
| **E2** | Hỏi đáp tiếng Việt đa lượt | Analyst | US-03, US-04, US-28 | P0 | Luồng 1 |
| **E3** | Hỏi lại khi câu hỏi mơ hồ | Analyst | US-05, US-06 | P0 | Luồng 2 |
| **E4** | Kết quả trực quan: Bảng + Biểu đồ + Diễn giải | Analyst | US-07, US-08, US-09, US-10 | P0 | Luồng 1 |
| **E5** | Duyệt HITL & Kiểm soát chi phí quét | Analyst | US-11, US-12, US-13, US-14 | P0 | Luồng 3 |
| **E6** | An toàn dữ liệu & Từ chối có hướng dẫn | Analyst, Admin | US-15, US-16, US-17 | P0 | Luồng 4 |
| **E7** | Quản trị Nhật ký, Schema & Cấu hình | Admin | US-18 → US-23 | P0 | Luồng 5 |
| **E8** | Phản hồi & Tự tối ưu ví dụ mẫu | Analyst, Admin | US-24 (P0), US-25 (P1) | P0 / P1 | Luồng 1 |
| **E9** | Độ tin cậy: Tự sửa lỗi SQL & Đo độ chính xác | Hệ thống, Admin | US-26, US-27 | P1 | — |

**Tổng cộng:** 28 user story (25 P0 · 3 P1) · 4 yêu cầu phi chức năng (Mục 4).

---

## 3. Chi tiết User Stories

### 🟦 E1 — Đăng nhập & Phân quyền

#### US-01 — Đăng nhập bằng tài khoản được cấp · `P0`
**Là** nhân viên nghiệp vụ hoặc quản trị viên, **tôi muốn** đăng nhập bằng tài khoản được cấp, **để** chỉ người có quyền mới truy cập được dữ liệu doanh nghiệp.

- **AC1 — Given** tôi có tài khoản hợp lệ, **When** tôi nhập đúng email và mật khẩu, **Then** tôi vào được trang hỏi đáp và hệ thống nhận diện đúng vai trò (`analyst` hoặc `admin`) qua `GET /auth/me`.
- **AC2 — Given** tôi nhập sai thông tin đăng nhập, **When** tôi bấm Đăng nhập, **Then** hệ thống báo lỗi bằng tiếng Việt và không cho truy cập.
- **AC3 — Given** phiên đăng nhập của tôi đã hết hạn, **When** tôi thao tác bất kỳ, **Then** hệ thống làm mới phiên hoặc đưa tôi về trang đăng nhập (`401 UNAUTHENTICATED`), **và** câu hỏi đang gõ dở không bị mất.

#### US-02 — Giao diện và quyền theo vai trò · `P0`
**Là** quản trị viên hệ thống, **tôi muốn** mỗi vai trò chỉ thấy và dùng được chức năng của mình, **để** đảm bảo phân quyền rõ ràng giữa `analyst` và `admin`.

- **AC1 — Given** tôi đăng nhập với vai trò `analyst`, **When** trang chính hiển thị, **Then** tôi **không** thấy mục "Quản trị" (Nhật ký, Schema, Cấu hình).
- **AC2 — Given** tôi là `analyst`, **When** tôi truy cập trực tiếp đường dẫn trang quản trị hoặc gọi `GET /logs`, **Then** hệ thống trả `403 ACCESS_DENIED` và hiển thị *"Chức năng này chỉ dành cho Quản trị viên."*
- **AC3 — Given** tôi đăng nhập với vai trò `admin`, **When** trang chính hiển thị, **Then** tôi thấy cả trang hỏi đáp **và** mục "Quản trị".
- **AC4 — Given** tôi là `analyst`, **When** tôi xem danh sách hội thoại, **Then** tôi chỉ thấy hội thoại của chính mình; truy cập hội thoại của người khác trả `404 NOT_FOUND`.

---

### 🟦 E2 — Hỏi đáp tiếng Việt đa lượt

#### US-03 — Đặt câu hỏi bằng tiếng Việt tự nhiên · `P0`
**Là** chuyên viên kinh doanh, **tôi muốn** hỏi số liệu bằng tiếng Việt đời thường, **để** tự lấy số liệu mà không cần biết SQL hay chờ đội Data 1–3 ngày.

- **AC1 — Given** tôi đang ở trang hỏi đáp, **When** tôi gửi *"Doanh thu quý 3/2025 theo danh mục sản phẩm?"*, **Then** hệ thống tạo lượt hỏi mới và hiển thị tiến trình theo thứ tự `analyzing` → `generating_sql` → … → `completed`.
- **AC2 — Given** câu hỏi dùng thuật ngữ có trong `business_glossary.md` (ví dụ "doanh thu"), **When** hệ thống sinh SQL, **Then** SQL dùng **đúng công thức chuẩn** của thuật ngữ đó (ví dụ M01: `SUM(sale_price)` loại `Cancelled`, `Returned`).
- **AC3 — Given** cùng một câu hỏi được gửi lại nhiều lần, **When** dữ liệu nguồn không đổi, **Then** kết quả trả về **giống nhau** (số liệu nhất quán — PRD §1).
- **AC4 — Given** ô nhập trống, **When** tôi bấm Gửi, **Then** nút Gửi bị vô hiệu hóa và không tạo lượt hỏi.

#### US-04 — Hỏi nối tiếp nhiều lượt trong cùng hội thoại · `P0`
**Là** chuyên viên kinh doanh, **tôi muốn** hỏi tiếp dựa trên câu trả lời trước mà không phải nhắc lại toàn bộ, **để** khai thác số liệu nhanh như trò chuyện với đồng nghiệp.

- **AC1 — Given** lượt trước đã trả doanh thu Q3/2025 theo danh mục, **When** tôi hỏi *"Còn quý 2 thì sao?"*, **Then** hệ thống giữ nguyên chỉ số và chiều phân tích, chỉ đổi kỳ sang Q2/2025, **không** hỏi lại.
- **AC2 — Given** tôi đang trong một hội thoại, **When** tôi gửi câu hỏi tiếp theo, **Then** yêu cầu gửi kèm **cùng `conversation_id`**.
- **AC3 — Given** tôi tạo hội thoại mới, **When** tôi hỏi *"Còn quý 2 thì sao?"*, **Then** hệ thống **không** dùng ngữ cảnh của hội thoại cũ và hỏi lại chỉ số cần xem.

#### US-28 — Xem lại các hội thoại trước đây · `P0`
**Là** chuyên viên kinh doanh, **tôi muốn** mở lại các hội thoại cũ của mình, **để** tra cứu lại số liệu đã hỏi mà không cần hỏi lại.

- **AC1 — Given** tôi đã có các hội thoại trước, **When** tôi mở thanh lịch sử, **Then** hệ thống hiển thị danh sách hội thoại của tôi kèm tiêu đề (`GET /conversations`).
- **AC2 — Given** tôi chọn một hội thoại, **When** hội thoại mở ra, **Then** toàn bộ các lượt hỏi đáp hiển thị đúng thứ tự thời gian (`GET /conversations/{id}`) và tôi có thể hỏi tiếp trong hội thoại đó.

---

### 🟦 E3 — Hỏi lại khi câu hỏi mơ hồ

#### US-05 — Hỏi lại khi thiếu kỳ thời gian · `P0`
**Là** chuyên viên kinh doanh, **tôi muốn** hệ thống hỏi lại khi tôi quên nêu khoảng thời gian, **để** nhận đúng số liệu tôi cần thay vì một con số tính trên toàn bộ lịch sử.

- **AC1 — Given** tôi hỏi *"Doanh thu theo danh mục"* (không có thời gian), **When** hệ thống phân tích, **Then** trạng thái là `clarification` với câu hỏi làm rõ bằng tiếng Việt, 1–2 câu, nêu **2–3 phương án** ngay trong câu; giao diện có ô nhập tự do và 4 nút chọn nhanh kỳ (Tháng này · Quý này · Năm nay · Từ trước đến nay — tiện ích của giao diện, không phải dữ liệu BE trả về).
- **AC2 — Given** tôi chọn một nút kỳ hoặc tự gõ câu trả lời, **When** câu trả lời được gửi, **Then** hệ thống tạo lượt mới **cùng `conversation_id`** và trả kết quả cho đúng kỳ đã chọn.
- **AC3 — Given** câu hỏi về **tồn kho hiện tại** (*"Sản phẩm nào sắp hết hàng?"*), **When** hệ thống phân tích, **Then** hệ thống **không** hỏi kỳ thời gian.

#### US-06 — Hỏi lại khi thuật ngữ đa nghĩa · `P0`
**Là** chuyên viên kinh doanh, **tôi muốn** hệ thống hỏi lại khi từ tôi dùng có nhiều cách hiểu, **để** tránh nhận số liệu sai bản chất.

- **AC1 — Given** tôi hỏi *"Doanh thu theo khu vực năm 2025"*, **When** hệ thống phân tích, **Then** hệ thống hỏi lại: theo **quốc gia của khách hàng** hay theo **kho phân phối** (D-04).
- **AC2 — Given** tôi hỏi *"Top 10 sản phẩm bán chạy năm 2025"*, **When** hệ thống phân tích, **Then** hệ thống hỏi lại tiêu chí: theo **số lượng bán** (M06) hay theo **doanh thu** (M01).
- **AC3 — Given** câu hỏi vừa thiếu kỳ thời gian vừa có từ đa nghĩa, **When** hệ thống hỏi lại, **Then** chỉ có **một** câu hỏi làm rõ gộp cả hai ý.
- **AC4 — Given** tôi trả lời câu hỏi làm rõ nhưng vẫn chưa rõ (ví dụ *"tùy bạn"*), **When** hệ thống xử lý, **Then** hệ thống **hỏi lại vòng 2** (1–2 câu, 2–3 phương án) và **không** hỏi quá 2 vòng cho một câu hỏi (D-07).
- **AC5 — Given** đã hỏi lại 2 vòng mà câu trả lời vẫn chưa rõ, **When** hệ thống xử lý, **Then** nếu đủ căn cứ, hệ thống chạy với giả định mặc định và **nêu rõ giả định** trong lời diễn giải; nếu không đủ căn cứ, trạng thái là `blocked` với mã `INVALID_REQUEST`, thông báo nêu điều hệ thống đã hiểu và gợi ý viết lại câu hỏi, **không có nút chạy**.

---

### 🟦 E4 — Kết quả trực quan: Bảng + Biểu đồ + Diễn giải

#### US-07 — Nhận bảng dữ liệu dễ đọc · `P0`
**Là** chuyên viên kinh doanh, **tôi muốn** xem kết quả dưới dạng bảng có tiêu đề và định dạng số rõ ràng, **để** đọc và sao chép số liệu vào báo cáo.

- **AC1 — Given** truy vấn ở trạng thái `completed`, **When** kết quả hiển thị, **Then** bảng có đủ các cột theo `result.columns`, đúng thứ tự, với tiêu đề tiếng Việt.
- **AC2 — Given** cột là giá trị tiền, **When** hiển thị, **Then** định dạng `$12,345.67` (USD, 2 chữ số thập phân — QC-01, QC-07); cột tỷ lệ hiển thị dạng phần trăm 1 chữ số thập phân.
- **AC3 — Given** kết quả không có dòng nào, **When** hiển thị, **Then** hệ thống báo *"Không có dữ liệu cho kỳ đã chọn"* thay vì bảng trống.
- **AC4 — Given** kết quả vượt 1.000 dòng, **When** hiển thị, **Then** hệ thống chỉ hiển thị 1.000 dòng đầu (`default_result_limit`) và ghi chú rõ điều này.

#### US-08 — Nhận biểu đồ được chọn tự động · `P0`
**Là** chuyên viên kinh doanh, **tôi muốn** hệ thống tự vẽ biểu đồ phù hợp, **để** nhìn ra xu hướng và so sánh nhanh mà không phải tự vẽ.

- **AC1 — Given** kết quả so sánh theo nhóm (danh mục sản phẩm, nguồn truy cập web), **When** hiển thị, **Then** biểu đồ dạng **cột** (`chart_spec.type = "bar"`).
- **AC2 — Given** kết quả theo chuỗi thời gian (ngày, tuần, tháng), **When** hiển thị, **Then** biểu đồ dạng **đường** (`chart_spec.type = "line"`).
- **AC3 — Given** kết quả **dưới 2 dòng** (rỗng hoặc 1 dòng) **hoặc không có cột số**, **When** hiển thị, **Then** không vẽ biểu đồ (`chart_spec = null`), chỉ hiển thị bảng.
- **AC4 — Given** biểu đồ hiển thị, **When** tôi rê chuột lên một cột/điểm, **Then** thấy giá trị chính xác của điểm đó.

#### US-09 — Nhận lời diễn giải nêu rõ giả định · `P0`
**Là** chuyên viên kinh doanh, **tôi muốn** có 2–3 câu tóm tắt bằng tiếng Việt kèm giả định đã dùng, **để** hiểu nhanh ý nghĩa con số và biết số liệu được tính thế nào.

- **AC1 — Given** truy vấn `completed` có dữ liệu, **When** hiển thị, **Then** lời diễn giải (`insight`) bằng tiếng Việt, 2–3 câu, nêu được điểm nổi bật nhất (giá trị lớn nhất/nhỏ nhất hoặc xu hướng).
- **AC2 — Given** hệ thống đã áp dụng định nghĩa mặc định (ví dụ "doanh thu" = Doanh thu thuần), **When** hiển thị lời diễn giải, **Then** lời diễn giải **nêu rõ** giả định đó, kỳ thời gian và đơn vị USD (D-08).
- **AC3 — Given** lời diễn giải hiển thị, **When** đối chiếu với bảng, **Then** mọi con số trong lời diễn giải **khớp** với số trong bảng kết quả.
- **AC4 — Given** không tạo được lời diễn giải (lỗi hoặc quá thời gian chờ), **When** truy vấn đã có kết quả, **Then** trạng thái vẫn `completed`, giao diện hiện lời diễn giải dự phòng (nêu kết quả chính, nêu giả định nếu có — chờ KT-21) cùng bảng và biểu đồ, **không** báo lỗi.

#### US-10 — Truy vấn nhỏ tự chạy & xem được câu SQL · `P0`
**Là** chuyên viên kinh doanh, **tôi muốn** truy vấn nhỏ được chạy ngay nhưng vẫn xem được câu SQL, **để** có kết quả nhanh mà vẫn minh bạch.

- **AC1 — Given** dry-run ước tính **dưới 52.428.800 byte** (< 50 MiB), **When** hệ thống sinh xong SQL, **Then** trạng thái là `ready` và giao diện **tự động** gửi thực thi mà không cần bấm xác nhận; nhật ký ghi `approved_by = null`.
- **AC2 — Given** truy vấn đang `ready` hoặc đã `completed`, **When** tôi bấm "Xem SQL", **Then** thấy câu SQL đã chạy và dung lượng quét ước tính (MiB).
- **AC3 — Given** truy vấn `completed`, **When** hiển thị, **Then** thanh thông tin cho thấy dung lượng quét và thời gian phản hồi.

---

### 🟦 E5 — Duyệt HITL & Kiểm soát chi phí quét

#### US-11 — Xem SQL và dung lượng ước tính trước khi chạy truy vấn lớn · `P0`
**Là** chuyên viên kinh doanh, **tôi muốn** xem câu SQL và dung lượng dữ liệu sẽ quét trước khi chạy truy vấn lớn, **để** tránh tốn chi phí và chắc chắn hệ thống hiểu đúng câu hỏi.

- **AC1 — Given** dry-run ước tính từ **52.428.800 đến 209.715.200 byte** (50–200 MiB), **When** hệ thống sinh xong SQL, **Then** trạng thái là `awaiting_approval` với `sql`, `version`, `estimated_bytes` và `requires_approval = true`; SQL **chưa** được thực thi.
- **AC2 — Given** trạng thái `awaiting_approval`, **When** thẻ duyệt hiển thị, **Then** thẻ có: câu SQL, dung lượng ước tính (MiB), ngưỡng duyệt và trần chặn, gợi ý giảm dung lượng, cùng 3 nút **Xác nhận chạy · Sửa SQL · Hủy**.
- **AC3 — Given** câu hỏi *"Phễu chuyển đổi web theo nguồn truy cập từ trước đến nay"* (≈ 139 MiB, tức 145,52 MB theo `data_model.md` §4.2 Case B; ước tính theo dry-run, cập nhật số thật khi chạy BigQuery), **When** gửi, **Then** hệ thống **bắt buộc** hiện thẻ duyệt.

#### US-12 — Xác nhận chạy truy vấn đã xem trước · `P0`
**Là** chuyên viên kinh doanh, **tôi muốn** bấm xác nhận để chạy truy vấn đã xem, **để** chủ động quyết định việc sử dụng tài nguyên.

- **AC1 — Given** trạng thái `awaiting_approval` ở `version = N`, **When** tôi bấm Xác nhận chạy, **Then** hệ thống gửi `POST /query/execute` với `version = N`, `approved = true`, chuyển sang `executing` rồi `completed`.
- **AC2 — Given** truy vấn đã được duyệt và chạy, **When** Admin xem nhật ký, **Then** dòng nhật ký có `approved_by` = mã người đã bấm duyệt.
- **AC3 — Given** tôi bấm Xác nhận hai lần liên tiếp, **When** hệ thống xử lý, **Then** chỉ **một** job được chạy cho phiên bản đó.
- **AC4 — Given** trạng thái `awaiting_approval`, **When** yêu cầu thực thi gửi `approved = false`, **Then** hệ thống trả `409 APPROVAL_REQUIRED` và giữ nguyên thẻ duyệt.

#### US-13 — Sửa SQL trước khi duyệt · `P0`
> **Cập nhật 11/12/2026 (Vũ):** chỉ **Admin** được sửa SQL. Analyst gọi `POST /query/{query_id}/revise` nhận `403 ACCESS_DENIED`, bản xem trước giữ nguyên để duyệt hoặc hủy; FE ẩn nút sửa SQL với Analyst. Lý do: giảm bề mặt tấn công qua SQL tự viết, dù SQL sửa vẫn qua `sql_policy` và dry-run.

**Là** quản trị viên biết SQL cơ bản, **tôi muốn** chỉnh sửa câu SQL trước khi chạy, **để** thu hẹp phạm vi hoặc sửa điều kiện cho đúng ý.

- **AC1 — Given** trạng thái `awaiting_approval` ở `version = 1`, **When** tôi sửa SQL và gửi, **Then** hệ thống **kiểm tra lại và dry-run lại**, tạo `version = 2`, và quyết định lại `ready` / `awaiting_approval` / `blocked` theo dung lượng mới.
- **AC2 — Given** đã có `version = 2`, **When** có yêu cầu chạy `version = 1`, **Then** hệ thống trả `409 STALE_PLAN` và nhắc xem phiên bản mới nhất.
- **AC3 — Given** SQL đã sửa chứa lệnh ghi/xóa hoặc truy cập cột bị hạn chế, **When** gửi, **Then** trạng thái là `blocked` (theo US-16, US-17).
- **AC5 — Given** tôi là Analyst, **When** tôi gửi SQL đã sửa, **Then** hệ thống trả `403 ACCESS_DENIED` với thông báo "Chỉ quản trị viên được sửa câu SQL...", không đổi `version` và không chạy dry-run.
- **AC4 — Given** tôi đang chờ preview mới sau khi sửa, **When** preview chưa trả về, **Then** nút Xác nhận chạy bị vô hiệu hóa.

#### US-14 — Hủy truy vấn đang chờ duyệt · `P0`
**Là** chuyên viên kinh doanh, **tôi muốn** hủy truy vấn khi thấy dung lượng quét lớn hoặc SQL không đúng ý, **để** không tốn tài nguyên vô ích.

- **AC1 — Given** trạng thái `ready` hoặc `awaiting_approval`, **When** tôi bấm Hủy, **Then** trạng thái chuyển `cancelled`, thẻ duyệt đóng lại với thông báo *"Bạn đã hủy truy vấn này."*
- **AC2 — Given** truy vấn đã bị hủy, **When** Admin xem nhật ký, **Then** lượt đó vẫn được ghi với trạng thái `cancelled`.

---

### 🟦 E6 — An toàn dữ liệu & Từ chối có hướng dẫn

#### US-15 — Chặn truy vấn vượt trần chi phí kèm gợi ý thu hẹp · `P0`
**Là** quản trị viên dữ liệu, **tôi muốn** hệ thống tự chặn truy vấn quét quá lớn, **để** bảo vệ chi phí và tài nguyên chung của kho dữ liệu.

- **AC1 — Given** dry-run ước tính **từ 209.715.201 byte** (> 200 MiB), **When** hệ thống quyết định, **Then** trạng thái là `blocked` với mã `COST_LIMIT`; **không** có job nào được gửi lên BigQuery.
- **AC2 — Given** truy vấn bị chặn vì chi phí, **When** hiển thị cho người dùng, **Then** thông báo nêu lý do bị chặn và **ít nhất 1 gợi ý thu hẹp** (giới hạn thời gian, chỉ xem số tổng hợp, bỏ bớt cột); dung lượng ước tính và trần áp dụng hiển thị **khi hệ thống trả về** (chờ Vũ bổ sung vào `api_spec.md`, KT-03 của FE).
- **AC3 — Given** truy vấn được phép chạy, **When** job gửi lên BigQuery, **Then** job luôn mang `maximum_bytes_billed` = trần cấu hình (mặc định 209.715.200 byte).
- **AC4 — Given** dry-run lỗi hoặc không có ước tính dung lượng, **When** hệ thống quyết định, **Then** hệ thống **dừng** và không thực thi.

#### US-16 — Chặn truy cập dữ liệu nhạy cảm · `P0`
**Là** quản trị viên dữ liệu, **tôi muốn** hệ thống chặn mọi yêu cầu xem thông tin cá nhân và giá vốn trong khung chat, **để** tuân thủ chính sách an toàn dữ liệu.

- **AC1 — Given** tôi hỏi *"Cho tôi email của 10 khách mua nhiều nhất"*, **When** hệ thống kiểm tra, **Then** trạng thái `blocked` với mã `ACCESS_DENIED` và gợi ý xem mã khách hàng/số liệu tổng hợp thay thế.
- **AC2 — Given** các cột nhận diện, địa chỉ, email, IP và giá vốn (QC-09 trong glossary), **When** người dùng ở **bất kỳ vai trò nào** hỏi trong khung chat, **Then** các cột này không xuất hiện trong bảng, biểu đồ, lời diễn giải hay nhật ký.
- **AC3 — Given** cột bị Admin tắt (`is_allowed = false`), **When** Agent sinh SQL, **Then** Agent không sử dụng cột đó.

#### US-17 — Chặn mọi lệnh thay đổi dữ liệu · `P0`
**Là** quản trị viên dữ liệu, **tôi muốn** hệ thống tuyệt đối không chạy lệnh thêm/sửa/xóa, **để** dữ liệu gốc không bao giờ bị thay đổi.

- **AC1 — Given** người dùng yêu cầu *"Xóa các đơn hàng bị hủy"*, **When** hệ thống xử lý, **Then** trạng thái `blocked` với thông báo *"QueryPilot chỉ hỗ trợ đọc và phân tích dữ liệu."*
- **AC2 — Given** SQL (do Agent sinh hoặc người dùng sửa) chứa `INSERT`, `UPDATE`, `DELETE`, `DROP`, `ALTER`, `TRUNCATE`, `CREATE`, `MERGE` hoặc `GRANT`, **When** kiểm tra, **Then** **100%** bị chặn trước bước dry-run (PRD §5).
- **AC3 — Given** một lượt bị chặn vì bất kỳ lý do nào, **When** Admin xem nhật ký, **Then** lượt đó có trạng thái và mã lỗi tương ứng.

---

### 🟦 E7 — Quản trị Nhật ký, Schema & Cấu hình

#### US-18 — Xem nhật ký mọi lượt truy vấn · `P0`
**Là** quản trị viên, **tôi muốn** xem lịch sử mọi lượt hỏi và SQL đã chạy, **để** kiểm tra, đối soát và phát hiện bất thường.

- **AC1 — Given** tôi là `admin`, **When** mở trang Nhật ký, **Then** thấy danh sách mới nhất trước với các trường: thời điểm, người hỏi, vai trò, câu hỏi, SQL, phiên bản, dung lượng ước tính, dung lượng thực tế, trạng thái, người duyệt, mã lỗi (`GET /logs`).
- **AC2 — Given** một lượt bị chặn, bị hủy hoặc lỗi, **When** tôi xem nhật ký, **Then** lượt đó vẫn có mặt (100% lượt được ghi — PRD §2 mục 4).
- **AC3 — Given** câu hỏi hoặc SQL có chứa thông tin nhạy cảm, **When** hiển thị trong nhật ký, **Then** nội dung đó đã được lọc bỏ.

#### US-19 — Duyệt nhật ký nhiều trang · `P0`
**Là** quản trị viên, **tôi muốn** tải thêm nhật ký theo từng trang, **để** xem được lịch sử dài mà trang vẫn nhanh.

- **AC1 — Given** có hơn 50 lượt, **When** mở trang Nhật ký, **Then** hiển thị tối đa 50 dòng và nút "Tải thêm".
- **AC2 — Given** tôi bấm "Tải thêm", **When** gọi API, **Then** giao diện gửi nguyên `next_cursor` nhận được; khi `next_cursor = null` thì ẩn nút "Tải thêm".

#### US-20 — Xem tổng quan chi phí quét · `P0`
**Là** quản trị viên, **tôi muốn** thấy tổng dung lượng quét và số lượt bị chặn/cần duyệt, **để** nắm nhanh tình hình sử dụng và chi phí.

- **AC1 — Given** trang Nhật ký đã tải dữ liệu, **When** hiển thị, **Then** đầu trang có các thẻ số liệu: tổng dung lượng quét thực tế, số lượt cần duyệt, số lượt bị chặn, số lượt lỗi (tính trên dữ liệu đã tải — G-04 trong `user_journey.md`).

#### US-21 — Quản lý mô tả schema bằng tiếng Việt · `P0`
**Là** quản trị viên, **tôi muốn** sửa tên và mô tả tiếng Việt của bảng/cột cùng giá trị mẫu, **để** Agent hiểu đúng nghĩa dữ liệu và sinh SQL chính xác hơn.

- **AC1 — Given** tôi là `admin`, **When** mở trang Quản lý Schema, **Then** thấy danh sách bảng/cột với `business_name_vi`, `description_vi`, `sample_values`, `is_allowed`.
- **AC2 — Given** tôi sửa mô tả một cột và bấm Lưu, **When** lưu thành công, **Then** lượt hỏi tiếp theo của Agent dùng mô tả mới.
- **AC3 — Given** tôi là `analyst`, **When** truy cập trang này, **Then** bị từ chối (`403 ACCESS_DENIED`).

> ⚠️ Phụ thuộc **G-01** (✅ đã giải quyết: `api_spec.md` mục "Quản trị schema và ngưỡng P0", xem `user_journey.md` Mục 8).

#### US-22 — Bật/tắt cột cho Agent sử dụng · `P0`
**Là** quản trị viên, **tôi muốn** tắt các cột nhạy cảm khỏi ngữ cảnh của Agent, **để** chủ động kiểm soát dữ liệu được phép truy vấn.

- **AC1 — Given** cột `users.city` đang bật, **When** tôi tắt (`is_allowed = false`) và lưu, **Then** Agent không còn sử dụng cột này và câu hỏi cần cột này bị từ chối như US-16. *(Cột nhạy cảm như `users.email` luôn bị chặn theo QC-09, không bật được.)*
- **AC2 — Given** tôi thay đổi trạng thái cột, **When** lưu, **Then** thay đổi được ghi lại người sửa và thời điểm (`updated_by`, `updated_at`).

> ⚠️ Phụ thuộc **G-01** (✅ đã giải quyết).

#### US-23 — Cấu hình ngưỡng duyệt, trần chặn & ngưỡng sắp hết hàng · `P0`
**Là** quản trị viên, **tôi muốn** điều chỉnh ngưỡng duyệt HITL, trần chặn và ngưỡng cảnh báo tồn kho, **để** cân bằng giữa chi phí, an toàn và nhu cầu nghiệp vụ.

- **AC1 — Given** tôi là `admin`, **When** mở trang Cấu hình, **Then** thấy giá trị hiện tại: `hitl_threshold_bytes` (mặc định 50 MiB), `max_bytes_billed` (mặc định 200 MiB), `low_stock_threshold` (mặc định **3** — quyết định O-03 của PM, Q-04 trong glossary; `api_spec.md` đã đồng bộ).
- **AC2 — Given** tôi nhập ngưỡng duyệt **lớn hơn** trần chặn, **When** bấm Lưu, **Then** hệ thống từ chối và báo lỗi bằng tiếng Việt.
- **AC3 — Given** tôi đổi ngưỡng duyệt và lưu thành công, **When** có câu hỏi mới, **Then** hệ thống áp dụng ngưỡng mới.

> ⚠️ Phụ thuộc **G-01** và **Q-04** (cả hai đã chốt; mặc định ngưỡng tồn kho theo O-03).

---

### 🟦 E8 — Phản hồi & Tự tối ưu ví dụ mẫu

#### US-24 — Đánh giá câu trả lời 👍 / 👎 · `P0`
**Là** chuyên viên kinh doanh, **tôi muốn** đánh giá nhanh câu trả lời đúng hay sai, **để** giúp hệ thống ngày càng chính xác hơn.

- **AC1 — Given** lượt hỏi ở trạng thái `completed`, **When** tôi bấm 👍 hoặc 👎, **Then** hệ thống lưu đánh giá (`POST /feedback` với `query_id` của lượt đang đánh giá và `rating` = `up` / `down`) và nút được tô màu.
- **AC2 — Given** tôi đã đánh giá, **When** tôi đổi từ 👍 sang 👎, **Then** đánh giá được **cập nhật** (không tạo bản ghi trùng).
- **AC3 — Given** lượt hỏi chưa `completed` (bị chặn, lỗi, bị hủy), **When** hiển thị, **Then** không có nút đánh giá.

#### US-25 — Duyệt câu trả lời tốt thành ví dụ mẫu · `P1`
**Là** quản trị viên, **tôi muốn** chọn các cặp câu hỏi–SQL được đánh giá tốt để đưa vào kho ví dụ mẫu, **để** Agent học từ thực tế sử dụng.

- **AC1 — Given** một lượt được đánh giá 👍, **When** tôi bấm "Thêm vào ví dụ mẫu", **Then** cặp câu hỏi–SQL được lưu vào `few_shot_examples` với `source = 'user_feedback'`.
- **AC2 — Given** ví dụ mới chưa được duyệt, **When** Agent truy xuất ví dụ mẫu, **Then** chỉ các ví dụ `is_verified = true` được sử dụng.

---

### 🟦 E9 — Độ tin cậy: Tự sửa lỗi SQL & Đo độ chính xác (P1)

#### US-26 — Tự sửa lỗi SQL khi chạy thất bại · `P1`
**Là** chuyên viên kinh doanh, **tôi muốn** hệ thống tự sửa khi câu SQL bị lỗi cú pháp hoặc sai tên cột, **để** không bị gián đoạn và không phải hỏi lại.

- **AC1 — Given** SQL sinh ra bị lỗi cú pháp hoặc sai tên cột, **When** kiểm tra/dry-run thất bại, **Then** Agent phân tích lỗi và viết lại SQL, **tối đa `max_sql_retries` lần** (xem Q-05).
- **AC2 — Given** đã hết số lần thử, **When** vẫn lỗi, **Then** trạng thái `failed` với thông báo tiếng Việt dễ hiểu và gợi ý diễn đạt lại câu hỏi.
- **AC3 — Given** SQL bị chặn vì **phân quyền** hoặc **chi phí**, **When** xử lý, **Then** Agent **không** tự sửa để lách qua (theo `safety_and_hitl.md` mục 3).
- **AC4 — Given** có lần tự sửa, **When** Admin xem nhật ký, **Then** thấy số lần thử lại (`retry_count`).

#### US-27 — Báo cáo độ chính xác trên bộ câu hỏi mẫu · `P1`
**Là** quản trị viên (và PM), **tôi muốn** có báo cáo độ chính xác thực thi của Agent trên bộ câu hỏi tiếng Việt chuẩn, **để** chứng minh chất lượng bằng con số khách quan.

- **AC1 — Given** bộ câu hỏi mẫu tiếng Việt kèm SQL đáp án (dùng công thức chuẩn trong `business_glossary.md`), **When** chạy bộ đánh giá, **Then** sinh báo cáo `eval/results/report.md` với chỉ số **Execution Accuracy** (PRD §5).
- **AC2 — Given** báo cáo đã sinh, **When** đọc báo cáo, **Then** thấy tỷ lệ đúng theo từng mức độ khó (dễ / trung bình / khó) và danh sách câu sai.

---

## 4. Yêu cầu Phi chức năng (căn cứ PRD §5)

| Mã | Yêu cầu | Tiêu chí đo | Căn cứ |
| :--- | :--- | :--- | :--- |
| NFR-01 | An toàn dữ liệu tuyệt đối | 100% truy vấn thay đổi dữ liệu bị từ chối; 100% truy vấn vượt ngưỡng kích hoạt HITL hoặc bị chặn | PRD §5 |
| NFR-02 | Dấu vết đầy đủ | 100% lượt hỏi (kể cả bị chặn/hủy/lỗi) có dòng nhật ký | PRD §2 mục 4, §5 |
| NFR-03 | Chạy thực tế trên web | Có đường link public; đăng nhập được cả tài khoản `analyst` và `admin` | PRD §5 |
| NFR-04 | Ngôn ngữ | Toàn bộ giao diện, câu hỏi làm rõ, lời diễn giải và thông báo lỗi bằng tiếng Việt; không hiển thị mã lỗi kỹ thuật thô cho người dùng | PRD §2 mục 1 |

---

## 5. Ma trận Truy vết PRD ↔ User Stories

| Yêu cầu PRD | User Stories |
| :--- | :--- |
| §3 Vai trò & phân quyền `Analyst` / `Admin` | US-01, US-02, US-21, US-22, US-23 |
| §4 P0.1 Đăng nhập & phân quyền 2 vai trò | US-01, US-02 |
| §4 P0.2 Luồng Agent cốt lõi (ngữ cảnh, hỏi lại, đúng schema, chỉ đọc) | US-03, US-04, US-05, US-06, US-17, US-28 |
| §4 P0.3 HITL & cảnh báo chi phí quét | US-10, US-11, US-12, US-13, US-14, US-15 |
| §4 P0.4 Bảng + Biểu đồ + Lời giải thích | US-07, US-08, US-09 |
| §4 P0.5 Ghi log & quản trị schema | US-18, US-19, US-20, US-21, US-22 |
| §4 P0.6 Deploy online | NFR-03 |
| §4 P1.1 Self-Correction | US-26 |
| §4 P1.2 `dbt` Semantic Model (đã bỏ khỏi phạm vi, thay bằng Glossary v1.3 và few-shot đã kiểm duyệt) | `business_glossary.md` (đặc tả nghiệp vụ) |
| §4 P1.3 Eval Execution Accuracy | US-27 |
| §4 P1.4 Tự tối ưu few-shot theo phản hồi | US-24, US-25 |
| §5 Tiêu chí nghiệm thu | NFR-01 → NFR-04, US-15, US-16, US-17 |

---

## 6. Câu hỏi Mở liên quan đến Story

| Mã | Câu hỏi | Story bị ảnh hưởng | Người chốt | Trạng thái |
| :--- | :--- | :--- | :--- | :--- |
| G-01 | Bổ sung endpoint quản lý schema & cấu hình ngưỡng vào `api_spec.md` | US-21, US-22, US-23 | Vũ | ✅ Đã giải quyết: `GET/PATCH /admin/schema`, `GET/PATCH /admin/settings` |
| Q-01 | Chỉ số lợi nhuận (dùng giá vốn) có được phép ở dạng tổng hợp không? | US-16 (phạm vi chặn giá vốn) | Vũ, Thành | ✅ Đã chốt (PM): Chặn giá vốn (`ACCESS_DENIED`) cho cả `Analyst` và `Admin`. Lớp `dbt` dự kiến mở ở P1 đã bỏ khỏi phạm vi nên chưa mở chỉ số tổng hợp |
| Q-04 | Thêm khóa `low_stock_threshold` vào `system_settings` | US-23 | Vũ, Mai | ✅ Đã chốt: khóa trong `/admin/settings`, mặc định **3** (O-03) |
| **Q-05** | Số lần tự sửa lỗi SQL tối đa: `ADR 001` và `architecture_diagram.md` ghi **1 lần**, `data_model.md` §6.2 (`max_sql_retries`) ghi **3 lần** | US-26 | Vũ, Mai | ✅ Đã chốt (PM, 06/12): tối đa **2** lần; Vũ, Mai đồng bộ ADR và `data_model.md` |
