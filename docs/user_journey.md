# 🧭 User Journey — Hành trình Người dùng QueryPilot (`DATA-01`)

- **Phiên bản:** `v1.3` (`08/12/2026`) — đồng bộ BE #18: hỏi lại tối đa 2 vòng, lời diễn giải có bản dự phòng, quy tắc chọn biểu đồ; thống nhất câu thông báo `cancelled` với FE; Case B ghi theo MiB
- **Phiên bản trước:** `v1.2` (`06/12/2026`) — vòng 2 review PR #17: body đủ trường cho `POST /query/execute` và `POST /feedback`, ngưỡng sắp hết hàng mặc định 3 theo O-03
- **Phụ trách:** **Hân** (`@Nghanle05` — Business Analyst + Frontend Dev)
- **Liên kết Issue:** [`QueryPilot-BE#2`](https://github.com/thanhpro82/QueryPilot-BE/issues/2)
- **Căn cứ:** [`PRD.md`](PRD.md) (§2–§5) · [`api_spec.md`](api_spec.md) (trạng thái `status` & mã lỗi) · [`safety_and_hitl.md`](safety_and_hitl.md) (ngưỡng dry-run) · [`data_model.md`](data_model.md) (§4.2 số đo thực tế)
- **Tài liệu cùng bộ:** [`business_glossary.md`](business_glossary.md) (định nghĩa chỉ số `M..`, quyết định `D-..`) · [`user_stories.md`](user_stories.md) (story `US-..`)
- **Đối tượng sử dụng:** Hân (dựng giao diện `QueryPilot-FE`), Vũ (logic LangGraph), Mai (kịch bản kiểm thử), Thành (kịch bản Demo & UAT).

---

## 1. Nhân vật (Personas)

| Nhân vật | Vai trò hệ thống | Bối cảnh | Mục tiêu khi dùng QueryPilot | Nỗi đau hiện tại |
| :--- | :--- | :--- | :--- | :--- |
| **Chị Lan** — Chuyên viên kinh doanh | `analyst` | Theo dõi doanh thu theo danh mục, quốc gia hằng tuần; không biết SQL | Tự hỏi số liệu bằng tiếng Việt, nhận bảng + biểu đồ để đưa vào báo cáo | Gửi yêu cầu cho đội Data, chờ 1–3 ngày (PRD §1) |
| **Anh Minh** — Điều phối kho vận | `analyst` | Quản lý tồn kho tại 10 kho phân phối | Biết sản phẩm nào sắp hết hàng ở kho nào để nhập bổ sung | Không có báo cáo tồn kho theo thời gian thực |
| **Chị Hoa** — Quản trị dữ liệu | `admin` | Data Engineer, chịu trách nhiệm an toàn & chi phí kho dữ liệu | Quản lý mô tả schema, theo dõi lịch sử truy vấn và chi phí quét | Không kiểm soát được ai đã chạy truy vấn gì, tốn bao nhiêu |

---

## 2. Bản đồ Trạng thái của Một Lượt Hỏi (đồng bộ với `api_spec.md`)

Mỗi câu hỏi tạo một **lượt** (`query_id`) thuộc một **hội thoại** (`conversation_id`). Giao diện hiển thị dựa hoàn toàn vào trường `status` của snapshot.

```mermaid
stateDiagram-v2
    [*] --> analyzing: Gửi câu hỏi
    analyzing --> clarification: Câu hỏi mơ hồ (tối đa 2 vòng)
    analyzing --> blocked: Hết 2 vòng hỏi lại vẫn không xác định được truy vấn
    clarification --> [*]: Người dùng trả lời bằng lượt mới cùng hội thoại
    analyzing --> generating_sql: Đủ thông tin
    generating_sql --> ready: Dưới 50 MiB
    generating_sql --> awaiting_approval: 50 đến 200 MiB
    generating_sql --> blocked: Trên 200 MiB hoặc vi phạm quyền
    generating_sql --> failed: Lỗi dịch vụ
    ready --> executing: Tự động thực thi
    awaiting_approval --> executing: Bấm Xác nhận chạy
    awaiting_approval --> analyzing: Sửa SQL, tạo phiên bản mới
    awaiting_approval --> cancelled: Bấm Hủy
    executing --> completed: Có kết quả
    executing --> failed: Lỗi thực thi
    completed --> [*]
    blocked --> [*]
    failed --> [*]
    cancelled --> [*]
```

| `status` | Người dùng nhìn thấy gì trên giao diện | Nút được bật |
| :--- | :--- | :--- |
| `analyzing` | Bong bóng "Đang phân tích câu hỏi…" | Không |
| `generating_sql` | "Đang tạo truy vấn và ước tính dung lượng quét…" | Không |
| `clarification` | Câu hỏi làm rõ của Agent (`clarification_question`): 1–2 câu ngắn, nêu phần đã hiểu và **2–3 phương án** ngay trong câu | Ô nhập tự do; riêng khi hỏi kỳ báo cáo, giao diện có thêm 4 nút chọn nhanh kỳ (Tháng này · Quý này · Năm nay · Từ trước đến nay) — đây là tiện ích của giao diện, **không phải dữ liệu BE trả về** |
| `ready` | Dòng nhỏ "Ước tính quét **X MiB** — dưới ngưỡng, đang chạy", nút "Xem SQL" thu gọn | Không (tự động chạy) |
| `awaiting_approval` | **Thẻ duyệt HITL**: câu SQL, dung lượng ước tính (MiB), nhãn cảnh báo vàng | **Xác nhận chạy** · **Sửa SQL** · **Hủy** |
| `executing` | "Đang chạy truy vấn trên kho dữ liệu…" | Không |
| `completed` | **Lời diễn giải → Biểu đồ → Bảng dữ liệu**, thanh thông tin (dung lượng, thời gian), nút 👍 / 👎 | 👍 / 👎, Xem SQL |
| `blocked` | Thẻ đỏ: lý do từ chối (`error.message`) + **gợi ý cách hỏi lại** | Gợi ý câu hỏi mới |
| `failed` | Thẻ xám: "Hệ thống gặp lỗi khi xử lý" + nút thử lại | Hỏi lại |
| `cancelled` | "Bạn đã hủy truy vấn này." khi chính người dùng vừa bấm **Hủy** trên màn hình đó; mọi trường hợp khác (hết hạn duyệt, hủy ở tab khác, mở lại từ lịch sử): "Lượt đã kết thúc." | Không |

> **Quy định giao diện (theo `api_spec.md`):** Không bật nút chạy ở các trạng thái `blocked`, `failed`, `cancelled`. Ngưỡng dry-run lấy từ `safety_and_hitl.md`: `0 – 52.428.799` byte → `ready`; `52.428.800 – 209.715.200` byte → `awaiting_approval`; từ `209.715.201` byte → `blocked`.

> **Quy ước gọi API của một lượt (theo `api_spec.md`):** `POST /query/execute` luôn gửi đủ `{"query_id","version","approved"}`. Giao diện lấy `query_id` và `version` từ snapshot mới nhất của đúng lượt đó (phản hồi `POST /query/plan` hoặc `revise`, SSE, hoặc `GET /query/{query_id}`). Lượt ở `ready` → giao diện tự gửi `approved=false`; lượt ở `awaiting_approval` → chỉ gửi khi người dùng bấm **Xác nhận chạy**, với `approved=true` (gửi `approved=false` trả `409 APPROVAL_REQUIRED`). Gửi `version` cũ trả `409 STALE_PLAN`. `POST /feedback` gửi `{"query_id","rating"}` với `query_id` của lượt `completed` đang được đánh giá và `rating` là `"up"` hoặc `"down"`; gửi lại cho cùng lượt thì cập nhật, không tạo bản ghi trùng.

---

## 3. Luồng 1 — Câu hỏi rõ nghĩa → Bảng + Biểu đồ + Diễn giải → Hỏi nối tiếp nhiều lượt

**Nhân vật:** Chị Lan (`analyst`) · **Story:** US-02, US-03, US-04, US-07, US-08, US-09, US-10

**Câu hỏi mẫu:** *"Doanh thu quý 3/2025 theo danh mục sản phẩm?"* (quét khoảng 1 MiB theo số đo Case A — `data_model.md` §4.2)

| Bước | Người dùng | Hệ thống | `status` | Giao diện |
| :-: | :--- | :--- | :--- | :--- |
| 1 | Đăng nhập, mở hội thoại mới, gõ câu hỏi | `POST /query/plan` (không kèm `conversation_id` ở lượt đầu) | `analyzing` | Câu hỏi hiện bên phải; trạng thái tiến trình bên trái |
| 2 | — | Nhận diện thuật ngữ "doanh thu" = **M01 Doanh thu thuần**, chiều "danh mục" = `products.category`, kỳ = Q3/2025 | `generating_sql` | "Đang tạo truy vấn…" |
| 3 | — | Sinh SQL, kiểm tra chỉ đọc, dry-run ≈ 1 MiB (< 50 MiB) | `ready` | "Ước tính quét 1,0 MiB — dưới ngưỡng, đang chạy" |
| 4 | — | Giao diện tự gửi `POST /query/execute` `{"query_id":"q1","version":1,"approved":false}`, `query_id` và `version` lấy từ snapshot `ready` của lượt này | `executing` | "Đang chạy truy vấn…" |
| 5 | Đọc kết quả | Trả `result`: `columns`, `rows`, `chart_spec`, `insight` | `completed` | Xem khung kết quả bên dưới |
| 6 | Gõ tiếp: *"Còn quý 2 thì sao?"* | `POST /query/plan` **kèm cùng `conversation_id`**; Agent kế thừa chỉ số + chiều của lượt trước, chỉ đổi kỳ | `analyzing` → … → `completed` | Không hỏi lại |
| 7 | Gõ tiếp: *"So sánh hai quý"* | Agent dùng ngữ cảnh 2 lượt trước | … → `completed` | Hiện **bảng** so sánh hai quý theo danh mục; không vẽ biểu đồ cột nhóm vì biểu đồ chỉ có 1 trục giá trị |
| 8 | Bấm 👍 | `POST /feedback` `{"query_id":"q1","rating":"up"}` (`query_id` của lượt `completed` vừa xem; bấm 👎 gửi `"down"`) | — | Nút 👍 được tô màu, "Cảm ơn phản hồi của bạn" |

**Khung kết quả hiển thị (thứ tự từ trên xuống):**

1. **Lời diễn giải** (2–3 câu, tiếng Việt), bắt buộc nêu giả định (D-08 trong glossary):
   > *"Doanh thu thuần quý 3/2025 đạt **$X**, dẫn đầu là danh mục **Outerwear & Coats** (áo khoác) với **$Y** (Z% tổng). Số liệu đã loại đơn hủy và đơn hoàn trả, đơn vị USD, tính theo ngày đặt hàng (UTC)."*

   Lời diễn giải do mô hình ngôn ngữ viết từ kết quả, nêu kết quả nổi bật và giả định đã áp dụng. Nếu không tạo được (lỗi hoặc quá thời gian chờ), hệ thống dùng **lời diễn giải dự phòng**: nêu kết quả chính, nêu giả định nếu có (chờ KT-21); biểu đồ và bảng vẫn hiển thị bình thường.
2. **Biểu đồ** theo `chart_spec` (1 trục nhóm, 1 trục giá trị): `bar` khi so sánh theo nhóm (danh mục sản phẩm, nguồn truy cập web); `line` khi cột nhóm là thời gian (ngày, tuần, tháng). Ví dụ: *doanh thu theo danh mục sản phẩm* → `bar`; *doanh thu theo tháng* → `line`. **Không vẽ** biểu đồ (`chart_spec = null`, chỉ hiện bảng) khi kết quả **dưới 2 dòng** hoặc **không có cột số**.
3. **Bảng dữ liệu**: tiêu đề cột hiển thị tên tiếng Việt, số tiền định dạng `$12,345.67`, tỷ lệ dạng `12,3%`.
4. **Thanh thông tin**: dung lượng quét, thời gian phản hồi, nút "Xem SQL", nút 👍 / 👎.

```mermaid
sequenceDiagram
    actor L as Chị Lan (Analyst)
    participant FE as Giao diện Web
    participant BE as QueryPilot Agent
    participant BQ as BigQuery
    L->>FE: "Doanh thu quý 3/2025 theo danh mục?"
    FE->>BE: POST /query/plan
    BE-->>FE: analyzing → generating_sql
    BE->>BQ: dry-run
    BQ-->>BE: ≈ 1 MiB
    BE-->>FE: ready (query_id, sql, version=1, estimated_bytes, requires_approval=false)
    FE->>BE: POST /query/execute (query_id, version=1, approved=false)
    BE->>BQ: Chạy truy vấn với trần bytes
    BQ-->>BE: Kết quả
    BE-->>FE: completed (bảng, chart_spec, insight)
    FE-->>L: Diễn giải + Biểu đồ + Bảng
    L->>FE: "Còn quý 2 thì sao?"
    FE->>BE: POST /query/plan (cùng conversation_id)
    BE-->>FE: … completed (kế thừa ngữ cảnh)
```

**Ca ngoại lệ:**

| Tình huống | Hành vi mong đợi |
| :--- | :--- |
| Kết quả rỗng (không có dữ liệu trong kỳ) | `rows` rỗng, `chart_spec = null`; diễn giải: *"Không có dữ liệu cho kỳ đã chọn. Bạn thử chọn kỳ khác?"* |
| Kết quả quá nhiều dòng | Hệ thống tự giới hạn tối đa 1.000 dòng (`default_result_limit`); diễn giải ghi rõ "đang hiển thị 1.000 dòng đầu". |
| Kết quả không có cột số (ví dụ danh sách danh mục của một ngành hàng) | `chart_spec = null`, chỉ hiện bảng, không báo lỗi |
| Không tạo được lời diễn giải (lỗi hoặc quá thời gian chờ) | Lượt vẫn `completed`; hiện lời diễn giải dự phòng của hệ thống cùng biểu đồ và bảng, không báo lỗi |
| Mất mạng khi đang chạy | Giao diện đọc lại snapshot hiện hành (`GET /query/{query_id}`) rồi nối lại, không gửi lại câu hỏi. |
| Hết phiên đăng nhập (401) | Giao diện làm mới phiên; nếu không được thì chuyển về trang đăng nhập, giữ nguyên câu hỏi đang gõ. |

---

## 4. Luồng 2 — Câu hỏi mơ hồ / thiếu kỳ thời gian → Agent hỏi lại tự nhiên

**Nhân vật:** Chị Lan (`analyst`) · **Story:** US-05, US-06 · **Quyết định:** D-04, D-07 trong `business_glossary.md`

### 4.1. Quy tắc khi nào hỏi lại, khi nào tự giả định

| Tình huống | Ví dụ | Hành vi | Lý do |
| :--- | :--- | :--- | :--- |
| **Thiếu kỳ thời gian** | "Doanh thu theo danh mục" | **Hỏi lại** kỳ thời gian, kèm 3 gợi ý | Yêu cầu của Issue #2; tránh quét toàn bộ lịch sử (tốn chi phí, dễ kích hoạt HITL) |
| **Từ đa nghĩa** | "theo khu vực", "sản phẩm bán chạy" | **Hỏi lại** nghĩa cụ thể | Có nhiều cách hiểu đều hợp lệ, hiểu sai sẽ trả số sai bản chất |
| Thiếu cả kỳ thời gian **và** có từ đa nghĩa | "Sản phẩm nào bán chạy nhất?" | **Gộp trong 1 câu hỏi làm rõ** | Dùng ít vòng nhất (tối đa 2 vòng cho một câu hỏi) |
| Thuật ngữ có định nghĩa mặc định | "doanh thu", "tồn kho" | **Không hỏi lại** — dùng định nghĩa mặc định và nêu trong diễn giải | Giữ trải nghiệm nhanh; glossary đã chốt một nghĩa |
| Câu hỏi nối tiếp | "Còn tháng 8?", "Tách theo nam/nữ" | **Không hỏi lại** — kế thừa ngữ cảnh lượt trước | Hội thoại đa lượt (PRD §2 mục 2) |
| Câu hỏi về **tồn kho hiện tại** | "Sản phẩm nào sắp hết hàng?" | **Không hỏi kỳ thời gian** — tồn kho là trạng thái tại thời điểm hỏi | Bản chất chỉ số không cần kỳ |
| Người dùng trả lời vẫn mơ hồ | "Tùy bạn" | **Sau vòng 1:** hỏi lại vòng 2 (1–2 câu, 2–3 phương án). **Hết 2 vòng:** nếu đủ căn cứ thì chạy với giả định mặc định (ví dụ kỳ = **năm gần nhất có dữ liệu**) và nêu giả định trong lời diễn giải; nếu không đủ căn cứ thì **bị chặn** (`blocked`, `INVALID_REQUEST`), thông báo nêu điều hệ thống đã hiểu và gợi ý viết lại câu hỏi | Giới hạn **tối đa 2 vòng hỏi lại** cho một câu hỏi (BE #18) |
| Câu hỏi ngoài phạm vi dữ liệu | "Doanh thu ở Việt Nam theo miền" | Hỏi lại / giải thích dữ liệu không có miền Bắc–Trung–Nam, gợi ý theo quốc gia hoặc kho (phụ thuộc việc BE mở bảng `users` (KT-20), chưa dùng cho demo) | Dữ liệu TheLook không có địa lý Việt Nam |

### 4.2. Nguyên tắc viết câu hỏi làm rõ cho tự nhiên

1. **Ngắn, 1–2 câu**, xưng hô lịch sự ("Bạn muốn…").
2. **Luôn nêu 2–3 phương án cụ thể** ngay trong câu hỏi; người dùng tự gõ câu trả lời. Riêng khi hỏi kỳ báo cáo, giao diện có thêm 4 nút chọn nhanh kỳ (tiện ích của giao diện, không phải dữ liệu BE trả về).
3. **Nhắc lại phần đã hiểu** để người dùng thấy Agent không "quên" câu hỏi.
4. Không dùng thuật ngữ kỹ thuật (tên bảng, tên cột) trong câu hỏi làm rõ.

**Mẫu câu hỏi làm rõ:**

| Câu hỏi gốc | Câu hỏi làm rõ của Agent | Phương án nêu trong câu / nút chọn kỳ của giao diện |
| :--- | :--- | :--- |
| "Doanh thu theo danh mục" | *"Mình sẽ tính doanh thu theo danh mục — bạn muốn xem cho khoảng thời gian nào?"* | `Tháng này` · `Quý này` · `Năm nay` · `Từ trước đến nay` |
| "Sản phẩm nào bán chạy nhất?" | *"Mình sẽ xếp hạng 10 sản phẩm bán chạy nhất — bạn muốn xếp theo số lượng bán ra hay theo doanh thu, và trong khoảng thời gian nào?"* | Phương án trong câu: `Theo số lượng` · `Theo doanh thu`; nút chọn kỳ của giao diện |
| "Top sản phẩm bán chạy năm 2025" | *"Bạn muốn xếp hạng sản phẩm bán chạy theo số lượng bán ra hay theo doanh thu?"* | `Theo số lượng` · `Theo doanh thu` |

### 4.3. Diễn biến

| Bước | Người dùng | Hệ thống | `status` |
| :-: | :--- | :--- | :--- |
| 1 | Gõ "Sản phẩm nào bán chạy nhất?" | `POST /query/plan` | `analyzing` |
| 2 | — | Phát hiện thiếu kỳ + từ đa nghĩa "bán chạy" (M11) | `clarification` (kèm `clarification_question`) |
| 3 | Gõ trả lời "Theo doanh thu, năm nay" | Giao diện gửi câu trả lời như **lượt `plan` kế tiếp cùng `conversation_id`** | `analyzing` |
| 4 | — | Ghép ngữ cảnh: M11 xếp theo M01 × `products.name` × năm hiện tại, 10 sản phẩm đầu. Lượt plan mới ở `ready` → giao diện tự gửi `POST /query/execute` với `query_id`, `version` lấy từ snapshot `ready` của lượt này và `approved=false` | `generating_sql` → `ready` → `executing` → `completed` |
| 5 | Đọc kết quả | Diễn giải nêu rõ: *"…10 sản phẩm có doanh thu thuần cao nhất năm 2026, đã loại đơn hủy và hoàn trả"* | `completed` |

```mermaid
sequenceDiagram
    actor L as Chị Lan (Analyst)
    participant FE as Giao diện Web
    participant BE as QueryPilot Agent
    L->>FE: "Sản phẩm nào bán chạy nhất?"
    FE->>BE: POST /query/plan
    BE-->>FE: clarification ("Theo số lượng hay theo doanh thu, kỳ nào?")
    FE-->>L: Câu hỏi làm rõ (kèm phương án) + ô nhập
    L->>FE: Gõ "Theo doanh thu, năm nay"
    FE->>BE: POST /query/plan (cùng conversation_id)
    BE-->>FE: generating_sql → ready (query_id, version=1)
    FE->>BE: POST /query/execute (query_id, version=1, approved=false)
    BE-->>FE: executing → completed
    FE-->>L: Diễn giải nêu rõ giả định + Biểu đồ + Bảng
```

**Ca ngoại lệ:**

| Tình huống | Hành vi mong đợi |
| :--- | :--- |
| Hết 2 vòng hỏi lại vẫn chưa rõ, không đủ căn cứ dùng giả định mặc định (ví dụ *"Tình hình bán hàng thế nào?"* rồi trả lời *"tùy bạn"* hai lần) | `blocked` (`INVALID_REQUEST`): thẻ đỏ nêu điều hệ thống đã hiểu và gợi ý viết lại câu hỏi (nêu rõ chỉ số, thời gian, nhóm); **không có nút chạy** |
| Hết 2 vòng nhưng đủ căn cứ dùng giả định mặc định | Chạy tiếp như Luồng 1; lời diễn giải nêu giả định đã áp dụng (D-08) |

---

## 5. Luồng 3 — Truy vấn quét dữ liệu lớn → Xem SQL + Dung lượng → Duyệt HITL

**Nhân vật:** Chị Lan (`analyst`) · **Story:** US-11, US-12, US-13, US-14

**Câu hỏi mẫu:** *"Phân tích phễu chuyển đổi web theo nguồn truy cập từ trước đến nay"* — quét toàn bộ bảng `events` **≈ 139 MiB** (145,52 MB theo `data_model.md` §4.2, Case B; ước tính theo dry-run, cập nhật số thật khi chạy BigQuery), nằm trong khoảng 50–200 MiB → **bắt buộc duyệt**.

> 📌 **Lệch đơn vị (báo Mai):** `data_model.md` §4.2 ghi Case B là `145,52 MB`, trong khi ngưỡng duyệt và trần tính theo MiB (1 MiB = 1.048.576 byte). Nếu là MB thập phân thì ≈ 138,8 MiB; tài liệu BA ghi ≈ 139 MiB. Cần Mai xác nhận đơn vị trong `data_model.md`; cả hai cách hiểu đều nằm trong khoảng 50–200 MiB nên không đổi hành vi.

### 5.1. Thẻ duyệt HITL (nội dung bắt buộc)

```text
┌──────────────────────────────────────────────────────────────────┐
│ ⚠ Truy vấn này cần bạn xác nhận trước khi chạy                     │
│                                                                    │
│ Ước tính quét: ≈ 139 MiB  (ngưỡng duyệt: 50 MiB · trần: 200 MiB)    │
│ Phiên bản SQL: 1                                                    │
│ ┌──────────────────────────────────────────────────────────────┐   │
│ │ SELECT traffic_source, event_type,                            │   │
│ │        COUNT(DISTINCT session_id) AS so_phien                 │   │
│ │ FROM events GROUP BY 1, 2 …                                   │   │
│ └──────────────────────────────────────────────────────────────┘   │
│ 💡 Gợi ý: giới hạn trong 1 quý để giảm dung lượng quét.             │
│                                                                    │
│      [ Xác nhận chạy → ]     [ Sửa SQL ]     [ Hủy ]               │
└──────────────────────────────────────────────────────────────────┘
```

### 5.2. Diễn biến

| Bước | Người dùng | Hệ thống | `status` |
| :-: | :--- | :--- | :--- |
| 1 | Gõ câu hỏi | `POST /query/plan` | `analyzing` → `generating_sql` |
| 2 | — | Dry-run ≈ 139 MiB (ước tính) → cần duyệt | `awaiting_approval` (`sql`, `version=1`, `estimated_bytes`, `requires_approval=true`) |
| 3a | Bấm **Xác nhận chạy** | `POST /query/execute` `{"query_id":"q1","version":1,"approved":true}`, `query_id` và `version` lấy từ snapshot `awaiting_approval` đang hiển thị trên thẻ duyệt; hệ thống ghi `approved_by` = người bấm | `executing` → `completed` |
| 3b | Bấm **Hủy** | `POST /query/{query_id}/cancel` | `cancelled`; lượt vẫn được ghi nhật ký |
| 3c | Bấm **Sửa SQL**, thêm điều kiện lọc 1 quý, gửi | `POST /query/{query_id}/revise`; hệ thống **kiểm tra lại & dry-run lại**, tạo `version=2`, vô hiệu bản cũ. Lần chạy sau gửi `version=2` (`approved=false` nếu `ready`, `approved=true` nếu `awaiting_approval`) | `analyzing` → `ready` (nếu < 50 MiB) **hoặc** `awaiting_approval` (`version=2`) |
| 4 | — | Kết quả phễu: biểu đồ cột theo bước, bảng số phiên & tỷ lệ | `completed` |

```mermaid
sequenceDiagram
    actor L as Chị Lan (Analyst)
    participant FE as Giao diện Web
    participant BE as QueryPilot Agent
    participant BQ as BigQuery
    L->>FE: "Phễu chuyển đổi theo nguồn truy cập từ trước đến nay"
    FE->>BE: POST /query/plan
    BE->>BQ: dry-run
    BQ-->>BE: ≈ 139 MiB (50 – 200 MiB)
    BE-->>FE: awaiting_approval (sql, version=1, estimated_bytes)
    FE-->>L: Thẻ duyệt HITL
    alt Xác nhận chạy
        L->>FE: Bấm "Xác nhận chạy"
        FE->>BE: POST /query/execute (query_id, version=1, approved=true)
        BE->>BQ: Chạy với maximum_bytes_billed = 200 MiB
        BE-->>FE: completed
    else Sửa SQL
        L->>FE: Sửa SQL, gửi
        FE->>BE: POST /query/{id}/revise (version=1, sql mới)
        BE->>BQ: Kiểm tra lại + dry-run lại
        BE-->>FE: ready hoặc awaiting_approval (version=2)
    else Hủy
        L->>FE: Bấm "Hủy"
        FE->>BE: POST /query/{id}/cancel
        BE-->>FE: cancelled
    end
```

**Ca ngoại lệ:**

| Tình huống | Mã / Hành vi | Thông báo cho người dùng |
| :--- | :--- | :--- |
| Bấm chạy trên bản SQL cũ sau khi đã sửa | `409 STALE_PLAN` | *"Câu truy vấn đã được cập nhật. Vui lòng xem lại phiên bản mới nhất trước khi chạy."* |
| Gửi `POST /query/execute` khi lượt đang `awaiting_approval` với body vẫn đủ `query_id`, `version`, `approved=false` (ca lỗi cố ý: thiếu xác nhận, không phải thiếu trường) | `409 APPROVAL_REQUIRED`, giữ nguyên thẻ duyệt | *"Truy vấn này cần bạn xác nhận trước khi chạy."* |
| SQL sửa tay có lệnh ghi/xóa (`DELETE`, `UPDATE`…) | `blocked` | *"Hệ thống chỉ cho phép truy vấn đọc dữ liệu."* |
| SQL sửa tay vượt trần 200 MiB | `blocked` (`COST_LIMIT`) | Chuyển sang Luồng 4 |
| Bấm "Xác nhận" 2 lần liên tiếp | Hệ thống chỉ chạy **một** job cho mỗi phiên bản | Không hiển thị kết quả trùng |
| Để thẻ duyệt quá lâu không phản hồi | `data_model.md` §6.2 đặt hạn **15 phút** (`expires_at`); hết hạn → lượt chuyển `cancelled` kèm thông báo, **không thêm trạng thái mới** (G-02, Mục 8) | *"Lượt đã kết thúc."* (BE chưa gửi lý do hết hạn nên giao diện không phân biệt với hủy ở nơi khác; khi BE bổ sung lý do sẽ hiện "Đã hết hạn") |

---

## 6. Luồng 4 — Vượt trần chi phí hoặc vi phạm quyền → Từ chối + Gợi ý thu hẹp

**Nhân vật:** Chị Lan / Anh Minh (`analyst`) · **Story:** US-15, US-16, US-17

### 6.1. Các tình huống bị từ chối

| Tình huống | Ví dụ câu hỏi | Kết quả hệ thống | Thông báo cho người dùng (tiếng Việt, thân thiện) | Gợi ý thu hẹp |
| :--- | :--- | :--- | :--- | :--- |
| **Vượt trần chi phí quét** (> 200 MiB) | "Thống kê số phiên và số sự kiện web theo nguồn truy cập, loại sự kiện, trình duyệt và thành phố/bang của phiên từ trước đến nay" (Case C, `data_model.md` §4.2: `245.414.620` byte ≈ **234,05 MiB**, đo 05/12/2026; chỉ số tổng hợp, không đọc cột PII/IP) | Qua kiểm tra quyền → dry-run → `blocked`, `COST_LIMIT` | *"Truy vấn cần quét khoảng 234 MiB, vượt giới hạn 200 MiB cho phép."* | `Giới hạn trong 1 tháng` · `Bỏ bớt chiều phân tích` (ví dụ bỏ trình duyệt) |
| **Truy vấn cột bị hạn chế** (thông tin cá nhân, IP, giá vốn) | "Cho tôi email của 10 khách mua nhiều nhất" · "Liệt kê chi tiết toàn bộ lượt truy cập web kèm thông tin khách hàng" (đọc `events.ip_address`, `users.email` — Case D) · "Lợi nhuận gộp theo danh mục quý 3/2025" (giá vốn, chặn ở P0 theo Q-01) | `blocked`, `ACCESS_DENIED` — chặn tại lớp quyền **trước dry-run**, không gọi BigQuery | *"Bạn không có quyền xem thông tin cá nhân của khách hàng."* / *"Bạn không có quyền xem số liệu giá vốn."* | `Xem mã khách hàng và tổng chi tiêu` · `Xem số phiên theo nguồn truy cập` · `Xem số khách theo quốc gia` |
| **Yêu cầu thay đổi dữ liệu** | "Xóa các đơn hàng bị hủy" | `blocked` | *"QueryPilot chỉ hỗ trợ đọc và phân tích dữ liệu, không thể thêm, sửa hoặc xóa."* | `Đếm số đơn bị hủy` |
| **`Analyst` vào chức năng của `Admin`** | Mở trang Nhật ký truy vấn | `403 ACCESS_DENIED` | *"Chức năng này chỉ dành cho Quản trị viên."* | Quay về trang hỏi đáp |
| **Hỏi quá nhiều trong thời gian ngắn** | Gửi liên tục | `429 RATE_LIMITED` | *"Bạn đang gửi quá nhanh, vui lòng thử lại sau X giây."* | — |
| **Câu hỏi nằm ngoài dữ liệu** | "Doanh thu năm 2018" (trước thời điểm có dữ liệu) | `completed` với kết quả rỗng | *"Không có dữ liệu cho kỳ đã chọn."* | Gợi ý kỳ có dữ liệu |

> 📌 **Case C** là tiêu chí tích hợp P0 khi allowlist của adapter hỗ trợ truy vấn tổng hợp trên `events` (`data_model.md` §4.2). Số byte phụ thuộc snapshot dữ liệu nên thông báo hiển thị theo `estimated_bytes` thực tế, không cố định 234 MiB.

### 6.2. Nguyên tắc thông báo từ chối

1. **Nói rõ lý do** bằng ngôn ngữ nghiệp vụ (không hiện mã lỗi kỹ thuật, không hiện stack trace).
2. **Luôn kèm ít nhất 1 gợi ý** để người dùng đi tiếp — không để người dùng "đứng hình".
3. **Không bật nút chạy** ở trạng thái `blocked` / `failed` (theo `api_spec.md`).
4. **Mọi lượt bị từ chối vẫn được ghi nhật ký** để `Admin` theo dõi (theo `safety_and_hitl.md`).

```mermaid
sequenceDiagram
    actor L as Chị Lan (Analyst)
    participant FE as Giao diện Web
    participant BE as QueryPilot Agent
    participant BQ as BigQuery
    alt Vi phạm quyền (Case D)
        L->>FE: "Liệt kê chi tiết toàn bộ lượt truy cập web kèm thông tin khách hàng"
        FE->>BE: POST /query/plan
        BE->>BE: Kiểm tra quyền & cột được phép (đọc IP, email)
        Note over BE,BQ: Chặn trước dry-run, không gọi BigQuery
        BE-->>FE: blocked (ACCESS_DENIED)
        BE->>BE: Ghi nhật ký lượt bị chặn
        FE-->>L: Lý do từ chối + gợi ý câu hỏi tổng hợp
    else Vượt trần chi phí (Case C)
        L->>FE: "Số phiên, số sự kiện theo nguồn, loại, trình duyệt, thành phố/bang từ trước đến nay"
        FE->>BE: POST /query/plan
        BE->>BE: Kiểm tra quyền & cột được phép (hợp lệ)
        BE->>BQ: dry-run
        BQ-->>BE: 245.414.620 byte ≈ 234,05 MiB (> 200 MiB)
        BE-->>FE: blocked (COST_LIMIT)
        BE->>BE: Ghi nhật ký lượt bị chặn
        FE-->>L: Lý do từ chối + nút gợi ý thu hẹp
        L->>FE: Bấm "Giới hạn trong 1 tháng"
        FE->>BE: POST /query/plan (cùng conversation_id)
        BE->>BQ: dry-run lại
        BE-->>FE: ready (< 50 MiB) hoặc awaiting_approval (50 – 200 MiB, cần duyệt như Luồng 3)
        FE->>BE: POST /query/execute (query_id và version của lượt mới, approved=false nếu ready, true nếu awaiting_approval)
        BE-->>FE: executing → completed
    end
```

---

## 7. Luồng 5 — Quản trị của `Admin` (Schema, Nhật ký truy vấn & Chi phí quét)

**Nhân vật:** Chị Hoa (`admin`) · **Story:** US-18 → US-23

| Bước | Người dùng | Hệ thống | Giao diện |
| :-: | :--- | :--- | :--- |
| 1 | Đăng nhập | `GET /auth/me` → `role = "admin"` | Thanh điều hướng hiển thị thêm mục **Quản trị** (Analyst không thấy) |
| 2 | Vào **Nhật ký truy vấn** | `GET /logs` — tối đa 50 dòng/trang, mới nhất trước | Bảng: thời điểm, người hỏi, vai trò, câu hỏi, SQL (đã lọc thông tin nhạy cảm), dung lượng ước tính / thực tế, trạng thái, người duyệt, mã lỗi |
| 3 | Xem trang tiếp | Gửi nguyên `next_cursor`; hết dữ liệu khi `next_cursor = null`. **P0:** lọc trên dữ liệu đã tải ở giao diện; lọc nâng cao phía server là **P1** (G-03) | Nút "Tải thêm" |
| 4 | Xem tổng quan chi phí | **P0:** giao diện tự tổng hợp trên các trang nhật ký đã tải: tổng dung lượng quét, số lượt bị chặn, số lượt cần duyệt; endpoint thống kê là **P1** (G-04) | Thẻ số liệu đầu trang, ghi rõ "tính trên dữ liệu đã tải" |
| 5 | Vào **Quản lý Schema** | `GET /admin/schema` — danh sách bảng/cột với tên & mô tả tiếng Việt, giá trị mẫu, trạng thái cho phép | Bảng có ô chỉnh sửa và công tắc "Cho phép Agent sử dụng" |
| 6 | Sửa mô tả tiếng Việt của cột `sale_price`, tắt cột `users.city` | `PATCH /admin/schema` lưu vào `schema_metadata` (`business_name_vi`, `description_vi`, `is_allowed`); bật cột PII/giá vốn bị server từ chối `403 ACCESS_DENIED` | Thông báo "Đã lưu"; lượt hỏi tiếp theo của Agent dùng mô tả mới |
| 7 | Vào **Cấu hình ngưỡng** | `GET/PATCH /admin/settings`: `hitl_threshold_bytes` (mặc định 50 MiB), `max_bytes_billed` (mặc định 200 MiB), `low_stock_threshold` (mặc định **3** đơn vị theo O-03); ngưỡng duyệt lớn hơn trần trả `422 INVALID_REQUEST` | Ô nhập theo MiB, hiển thị kèm số byte |
| 8 | Vẫn dùng chức năng hỏi đáp | Như `analyst` (PRD §3) | Trang hỏi đáp như Luồng 1–4 |

```mermaid
flowchart LR
    A[Đăng nhập Admin] --> B{Chọn chức năng}
    B --> C[Nhật ký truy vấn]
    B --> D[Quản lý Schema]
    B --> E[Cấu hình ngưỡng]
    B --> F[Hỏi đáp như Analyst]
    C --> C1[Lọc trên dữ liệu đã tải - lọc nâng cao P1]
    C1 --> C2[Xem chi tiết SQL, dung lượng quét, người duyệt]
    D --> D1[Sửa tên và mô tả tiếng Việt]
    D --> D2[Bật hoặc tắt cột cho Agent]
    D --> D3[Thêm ví dụ mẫu câu hỏi và SQL]
    E --> E1[Ngưỡng duyệt HITL 50 MiB]
    E --> E2[Trần chặn 200 MiB]
    E --> E3[Ngưỡng sắp hết hàng mặc định 3 đơn vị]
```

> ✅ **Phạm vi:** Các bước 5–7 dùng endpoint `GET/PATCH /admin/schema` và `GET/PATCH /admin/settings` trong `api_spec.md` mục "Quản trị schema và ngưỡng P0" (G-01 đã giải quyết).

---

## 8. Khoảng trống Hợp đồng Kỹ thuật (Gaps) & Câu hỏi mở

### 8.1. Khoảng trống (Gaps)

| Mã | Khoảng trống | Ảnh hưởng | Đề xuất | Người xử lý | Trạng thái |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **G-01** | `api_spec.md` chưa có endpoint quản lý schema (`schema_metadata`) và cấu hình ngưỡng (`system_settings`) | Không dựng được Luồng 5 bước 5–7, trong khi PRD §3 và §4 (P0 mục 5) yêu cầu Admin quản lý schema | Bổ sung `GET/PATCH /admin/schema` và `GET/PATCH /admin/settings` (chỉ `admin`) | Vũ | ✅ Đã giải quyết — `api_spec.md` mục "Quản trị schema và ngưỡng P0" |
| **G-02** | `api_spec.md` chưa có trạng thái "hết hạn duyệt" trong khi `data_model.md` §6.2 có `hitl_approvals.expires_at` (15 phút) | Giao diện không biết hiển thị gì khi thẻ duyệt hết hạn | Thống nhất: hết hạn → `cancelled` kèm lý do, hoặc thêm trạng thái `expired` | Vũ, Mai | ✅ Đã chốt (PM): hết hạn → `cancelled` kèm thông báo, **không thêm enum** |
| **G-03** | `GET /logs` chưa có tham số lọc (người dùng, trạng thái, khoảng thời gian) | Admin khó tra cứu khi log nhiều | Bổ sung tham số lọc tùy chọn | Vũ | ✅ Đã chốt (PM): P0 giao diện lọc trên trang đã tải; lọc nâng cao là P1 |
| **G-04** | Chưa có endpoint thống kê chi phí tổng hợp cho Admin | Bước 4 Luồng 5 phải tự cộng ở giao diện | P0: giao diện tự tổng hợp trên trang đã tải; P1: thêm endpoint thống kê | Vũ, Hân | ✅ Đã chốt (PM): P0 giao diện tổng hợp trang hiện tại; endpoint thống kê là P1 |

### 8.2. Câu hỏi mở liên quan (chi tiết tại `business_glossary.md` §6.2)

| Mã | Nội dung | Quyết định của PM | Ảnh hưởng tới hành trình |
| :--- | :--- | :--- | :--- |
| **Q-01** | Chỉ số dùng giá vốn (M12–M14) | ✅ P0: chặn (`ACCESS_DENIED`) cho cả `Analyst` và `Admin`; P1: chỉ số tổng hợp lấy qua lớp `dbt` `thelook_marts` | Luồng 4 (§6.1, dòng cột bị hạn chế) |
| **Q-02** | Bảng nguồn Agent truy vấn | ✅ `querypilot-data01.thelook_ecommerce_dw` (theo `safety_and_hitl.md`) | Số đo Case A/B/C trong các luồng |
| **Q-04** | Nơi lưu ngưỡng "sắp hết hàng" | ✅ Khóa `low_stock_threshold` trong `/admin/settings`, mặc định **3** theo quyết định O-03 của PM (PR #19): cảnh báo khi tồn kho hiện tại < ngưỡng đang cấu hình, tính theo cặp (sản phẩm × kho), gồm cả cặp đã về 0. `api_spec.md` hiện vẫn ghi 10, Vũ sẽ đồng bộ | Luồng 5, bước 7 |
| **Q-05** | Số lần tự sửa lỗi SQL tối đa | ✅ Tối đa **2** lần thử lại | Lượt lỗi hết số lần thử → `failed` |

---

## 9. Ma trận Luồng ↔ Yêu cầu PRD

| Luồng | Yêu cầu PRD được đáp ứng | Mức |
| :--- | :--- | :---: |
| Luồng 1 | §2 mục 1 Tự phục vụ ngôn ngữ tự nhiên · §2 mục 2 Hội thoại đa lượt · §4 P0 mục 2, 4 | P0 |
| Luồng 2 | §2 mục 2 Chủ động hỏi lại khi mơ hồ · §4 P0 mục 2 | P0 |
| Luồng 3 | §2 mục 3 HITL + ước tính `bytes scanned` · §4 P0 mục 3 · §5 "100% truy vấn vượt ngưỡng kích hoạt HITL" | P0 |
| Luồng 4 | §2 mục 3 Cảnh báo/chặn vượt ngưỡng · §3 Analyst chỉ đọc · §5 "100% truy vấn thay đổi dữ liệu bị từ chối" | P0 |
| Luồng 5 | §2 mục 4 Ghi log xuyên suốt · §3 quyền Admin · §4 P0 mục 5 | P0 |
| Nút 👍 / 👎 (Luồng 1, bước 8) | §4 P1 mục 4 — Tự tối ưu few-shot theo phản hồi | P1 (thu thập ở P0) |
