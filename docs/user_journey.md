# 🧭 User Journey — Hành trình Người dùng QueryPilot (`DATA-01`)

- **Phiên bản:** `v1.0` (`04/12/2026`)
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
    analyzing --> clarification: Câu hỏi mơ hồ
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
| `clarification` | Câu hỏi làm rõ của Agent (`clarification_question`) kèm các gợi ý trả lời nhanh | Ô nhập / chip gợi ý |
| `ready` | Dòng nhỏ "Ước tính quét **X MiB** — dưới ngưỡng, đang chạy", nút "Xem SQL" thu gọn | Không (tự động chạy) |
| `awaiting_approval` | **Thẻ duyệt HITL**: câu SQL, dung lượng ước tính (MiB), nhãn cảnh báo vàng | **Xác nhận chạy** · **Sửa SQL** · **Hủy** |
| `executing` | "Đang chạy truy vấn trên kho dữ liệu…" | Không |
| `completed` | **Lời diễn giải → Biểu đồ → Bảng dữ liệu**, thanh thông tin (dung lượng, thời gian), nút 👍 / 👎 | 👍 / 👎, Xem SQL |
| `blocked` | Thẻ đỏ: lý do từ chối (`error.message`) + **gợi ý cách hỏi lại** | Gợi ý câu hỏi mới |
| `failed` | Thẻ xám: "Hệ thống gặp lỗi khi xử lý" + nút thử lại | Hỏi lại |
| `cancelled` | "Bạn đã hủy truy vấn này." | Không |

> **Quy định giao diện (theo `api_spec.md`):** Không bật nút chạy ở các trạng thái `blocked`, `failed`, `cancelled`. Ngưỡng dry-run lấy từ `safety_and_hitl.md`: `0 – 52.428.799` byte → `ready`; `52.428.800 – 209.715.200` byte → `awaiting_approval`; từ `209.715.201` byte → `blocked`.

---

## 3. Luồng 1 — Câu hỏi rõ nghĩa → Bảng + Biểu đồ + Diễn giải → Hỏi nối tiếp nhiều lượt

**Nhân vật:** Chị Lan (`analyst`) · **Story:** US-02, US-03, US-04, US-07, US-08, US-09, US-10

**Câu hỏi mẫu:** *"Doanh thu quý 3/2025 theo danh mục sản phẩm?"* (quét khoảng 1 MiB theo số đo Case A — `data_model.md` §4.2)

| Bước | Người dùng | Hệ thống | `status` | Giao diện |
| :-: | :--- | :--- | :--- | :--- |
| 1 | Đăng nhập, mở hội thoại mới, gõ câu hỏi | `POST /query/plan` (không kèm `conversation_id` ở lượt đầu) | `analyzing` | Câu hỏi hiện bên phải; trạng thái tiến trình bên trái |
| 2 | — | Nhận diện thuật ngữ "doanh thu" = **M01 Doanh thu thuần**, chiều "danh mục" = `products.category`, kỳ = Q3/2025 | `generating_sql` | "Đang tạo truy vấn…" |
| 3 | — | Sinh SQL, kiểm tra chỉ đọc, dry-run ≈ 1 MiB (< 50 MiB) | `ready` | "Ước tính quét 1,0 MiB — dưới ngưỡng, đang chạy" |
| 4 | — | Giao diện tự gửi `POST /query/execute` (`approved=false`) | `executing` | "Đang chạy truy vấn…" |
| 5 | Đọc kết quả | Trả `result`: `columns`, `rows`, `chart_spec`, `insight` | `completed` | Xem khung kết quả bên dưới |
| 6 | Gõ tiếp: *"Còn quý 2 thì sao?"* | `POST /query/plan` **kèm cùng `conversation_id`**; Agent kế thừa chỉ số + chiều của lượt trước, chỉ đổi kỳ | `analyzing` → … → `completed` | Không hỏi lại |
| 7 | Gõ tiếp: *"So sánh hai quý trên cùng biểu đồ"* | Agent dùng ngữ cảnh 2 lượt trước | … → `completed` | Biểu đồ cột nhóm 2 quý |
| 8 | Bấm 👍 | `POST /feedback` `{"rating":"up"}` | — | Nút 👍 được tô màu, "Cảm ơn phản hồi của bạn" |

**Khung kết quả hiển thị (thứ tự từ trên xuống):**

1. **Lời diễn giải** (2–3 câu, tiếng Việt), bắt buộc nêu giả định (D-08 trong glossary):
   > *"Doanh thu thuần quý 3/2025 đạt **$X**, dẫn đầu là danh mục **Outerwear & Coats** (áo khoác) với **$Y** (Z% tổng). Số liệu đã loại đơn hủy và đơn hoàn trả, đơn vị USD, tính theo ngày đặt hàng (UTC)."*
2. **Biểu đồ** theo `chart_spec`: `bar` khi so sánh theo nhóm (danh mục, quốc gia, kho); `line` khi theo chuỗi thời gian (ngày, tuần, tháng). Không vẽ biểu đồ khi kết quả chỉ có 1 dòng (`chart_spec = null`).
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
    BE-->>FE: ready (sql, estimated_bytes, requires_approval=false)
    FE->>BE: POST /query/execute (approved=false)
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
| Thiếu cả kỳ thời gian **và** có từ đa nghĩa | "Doanh thu theo khu vực" | **Gộp trong 1 câu hỏi làm rõ** | Tránh hỏi lại nhiều vòng |
| Thuật ngữ có định nghĩa mặc định | "doanh thu", "tồn kho" | **Không hỏi lại** — dùng định nghĩa mặc định và nêu trong diễn giải | Giữ trải nghiệm nhanh; glossary đã chốt một nghĩa |
| Câu hỏi nối tiếp | "Còn tháng 8?", "Tách theo nam/nữ" | **Không hỏi lại** — kế thừa ngữ cảnh lượt trước | Hội thoại đa lượt (PRD §2 mục 2) |
| Câu hỏi về **tồn kho hiện tại** | "Sản phẩm nào sắp hết hàng?" | **Không hỏi kỳ thời gian** — tồn kho là trạng thái tại thời điểm hỏi | Bản chất chỉ số không cần kỳ |
| Người dùng trả lời vẫn mơ hồ | "Tùy bạn" | Dùng giả định mặc định (**năm gần nhất có dữ liệu**; "khu vực" = **quốc gia của khách hàng**) và nêu rõ | Giới hạn **tối đa 1 lần hỏi lại mỗi lượt** |
| Câu hỏi ngoài phạm vi dữ liệu | "Doanh thu ở Việt Nam theo miền" | Hỏi lại / giải thích dữ liệu không có miền Bắc–Trung–Nam, gợi ý theo quốc gia hoặc kho | Dữ liệu TheLook không có địa lý Việt Nam |

### 4.2. Nguyên tắc viết câu hỏi làm rõ cho tự nhiên

1. **Ngắn, một câu hỏi duy nhất**, xưng hô lịch sự ("Bạn muốn…").
2. **Luôn kèm 2–4 lựa chọn gợi ý** dạng nút bấm nhanh; người dùng vẫn có thể tự gõ.
3. **Nhắc lại phần đã hiểu** để người dùng thấy Agent không "quên" câu hỏi.
4. Không dùng thuật ngữ kỹ thuật (tên bảng, tên cột) trong câu hỏi làm rõ.

**Mẫu câu hỏi làm rõ:**

| Câu hỏi gốc | Câu hỏi làm rõ của Agent | Gợi ý trả lời nhanh |
| :--- | :--- | :--- |
| "Doanh thu theo danh mục" | *"Mình sẽ tính doanh thu theo danh mục — bạn muốn xem cho khoảng thời gian nào?"* | `Tháng này` · `Quý này` · `Năm nay` · `Từ trước đến nay` |
| "Doanh thu theo khu vực" | *"Bạn muốn xem doanh thu theo quốc gia của khách hàng hay theo kho phân phối, và trong khoảng thời gian nào?"* | `Theo quốc gia – năm nay` · `Theo kho – năm nay` · `Theo quốc gia – quý này` |
| "Top sản phẩm bán chạy năm 2025" | *"Bạn muốn xếp hạng sản phẩm bán chạy theo số lượng bán ra hay theo doanh thu?"* | `Theo số lượng` · `Theo doanh thu` |

### 4.3. Diễn biến

| Bước | Người dùng | Hệ thống | `status` |
| :-: | :--- | :--- | :--- |
| 1 | Gõ "Doanh thu theo khu vực" | `POST /query/plan` | `analyzing` |
| 2 | — | Phát hiện thiếu kỳ + từ đa nghĩa "khu vực" | `clarification` (kèm `clarification_question`) |
| 3 | Bấm gợi ý "Theo quốc gia – năm nay" | Giao diện gửi câu trả lời như **lượt `plan` kế tiếp cùng `conversation_id`** | `analyzing` |
| 4 | — | Ghép ngữ cảnh: M01 × `users.country` × năm hiện tại | `generating_sql` → `ready` → `executing` → `completed` |
| 5 | Đọc kết quả | Diễn giải nêu rõ: *"…theo quốc gia của khách hàng, năm 2026, đã loại đơn hủy và hoàn trả"* | `completed` |

```mermaid
sequenceDiagram
    actor L as Chị Lan (Analyst)
    participant FE as Giao diện Web
    participant BE as QueryPilot Agent
    L->>FE: "Doanh thu theo khu vực"
    FE->>BE: POST /query/plan
    BE-->>FE: clarification ("Theo quốc gia hay theo kho, kỳ nào?")
    FE-->>L: Câu hỏi làm rõ + nút gợi ý
    L->>FE: Bấm "Theo quốc gia – năm nay"
    FE->>BE: POST /query/plan (cùng conversation_id)
    BE-->>FE: generating_sql → ready → executing → completed
    FE-->>L: Diễn giải nêu rõ giả định + Biểu đồ + Bảng
```

---

## 5. Luồng 3 — Truy vấn quét dữ liệu lớn → Xem SQL + Dung lượng → Duyệt HITL

**Nhân vật:** Chị Lan (`analyst`) · **Story:** US-11, US-12, US-13, US-14

**Câu hỏi mẫu:** *"Phân tích phễu chuyển đổi web theo nguồn truy cập từ trước đến nay"* — quét toàn bộ bảng `events` khoảng **145,5 MiB** (Case B, `data_model.md` §4.2), nằm trong khoảng 50–200 MiB → **bắt buộc duyệt**.

### 5.1. Thẻ duyệt HITL (nội dung bắt buộc)

```text
┌──────────────────────────────────────────────────────────────────┐
│ ⚠ Truy vấn này cần bạn xác nhận trước khi chạy                     │
│                                                                    │
│ Ước tính quét: 145,5 MiB  (ngưỡng duyệt: 50 MiB · trần: 200 MiB)    │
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
| 2 | — | Dry-run ≈ 145,5 MiB → cần duyệt | `awaiting_approval` (`sql`, `version=1`, `estimated_bytes`, `requires_approval=true`) |
| 3a | Bấm **Xác nhận chạy** | `POST /query/execute` `{"version":1,"approved":true}`; hệ thống ghi `approved_by` = người bấm | `executing` → `completed` |
| 3b | Bấm **Hủy** | `POST /query/{query_id}/cancel` | `cancelled`; lượt vẫn được ghi nhật ký |
| 3c | Bấm **Sửa SQL**, thêm điều kiện lọc 1 quý, gửi | `POST /query/{query_id}/revise`; hệ thống **kiểm tra lại & dry-run lại**, tạo `version=2`, vô hiệu bản cũ | `analyzing` → `ready` (nếu < 50 MiB) **hoặc** `awaiting_approval` (`version=2`) |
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
    BQ-->>BE: ≈ 145,5 MiB (50 – 200 MiB)
    BE-->>FE: awaiting_approval (sql, version=1, estimated_bytes)
    FE-->>L: Thẻ duyệt HITL
    alt Xác nhận chạy
        L->>FE: Bấm "Xác nhận chạy"
        FE->>BE: POST /query/execute (version=1, approved=true)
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
| Gửi chạy mà không xác nhận (`approved=false`) | `409 APPROVAL_REQUIRED`, giữ nguyên thẻ duyệt | *"Truy vấn này cần bạn xác nhận trước khi chạy."* |
| SQL sửa tay có lệnh ghi/xóa (`DELETE`, `UPDATE`…) | `blocked` | *"Hệ thống chỉ cho phép truy vấn đọc dữ liệu."* |
| SQL sửa tay vượt trần 200 MiB | `blocked` (`COST_LIMIT`) | Chuyển sang Luồng 4 |
| Bấm "Xác nhận" 2 lần liên tiếp | Hệ thống chỉ chạy **một** job cho mỗi phiên bản | Không hiển thị kết quả trùng |
| Để thẻ duyệt quá lâu không phản hồi | `data_model.md` §6.2 đặt hạn **15 phút** (`expires_at`) | *"Yêu cầu duyệt đã hết hạn, vui lòng gửi lại câu hỏi."* — xem **G-02** (Mục 8) |

---

## 6. Luồng 4 — Vượt trần chi phí hoặc vi phạm quyền → Từ chối + Gợi ý thu hẹp

**Nhân vật:** Chị Lan / Anh Minh (`analyst`) · **Story:** US-15, US-16, US-17

### 6.1. Các tình huống bị từ chối

| Tình huống | Ví dụ câu hỏi | Kết quả hệ thống | Thông báo cho người dùng (tiếng Việt, thân thiện) | Gợi ý thu hẹp |
| :--- | :--- | :--- | :--- | :--- |
| **Vượt trần chi phí quét** (> 200 MiB) | "Liệt kê chi tiết toàn bộ lượt truy cập web kèm thông tin khách hàng" (≈ 296 MiB, Case C) | `blocked`, `COST_LIMIT` | *"Truy vấn cần quét khoảng 296 MiB, vượt giới hạn 200 MiB cho phép."* | `Giới hạn trong 1 tháng` · `Chỉ xem số liệu tổng hợp` · `Bỏ bớt cột chi tiết` |
| **Truy vấn cột bị hạn chế** (thông tin cá nhân, giá vốn) | "Cho tôi email của 10 khách mua nhiều nhất" | `blocked`, `ACCESS_DENIED` | *"Bạn không có quyền xem thông tin cá nhân của khách hàng."* | `Xem mã khách hàng và tổng chi tiêu` · `Xem số khách theo quốc gia` |
| **Yêu cầu thay đổi dữ liệu** | "Xóa các đơn hàng bị hủy" | `blocked` | *"QueryPilot chỉ hỗ trợ đọc và phân tích dữ liệu, không thể thêm, sửa hoặc xóa."* | `Đếm số đơn bị hủy` |
| **`Analyst` vào chức năng của `Admin`** | Mở trang Nhật ký truy vấn | `403 ACCESS_DENIED` | *"Chức năng này chỉ dành cho Quản trị viên."* | Quay về trang hỏi đáp |
| **Hỏi quá nhiều trong thời gian ngắn** | Gửi liên tục | `429 RATE_LIMITED` | *"Bạn đang gửi quá nhanh, vui lòng thử lại sau X giây."* | — |
| **Câu hỏi nằm ngoài dữ liệu** | "Doanh thu năm 2018" (trước thời điểm có dữ liệu) | `completed` với kết quả rỗng | *"Không có dữ liệu cho kỳ đã chọn."* | Gợi ý kỳ có dữ liệu |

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
    L->>FE: "Toàn bộ lượt truy cập web kèm thông tin khách hàng"
    FE->>BE: POST /query/plan
    BE->>BE: Kiểm tra quyền & cột được phép
    alt Vi phạm quyền
        BE-->>FE: blocked (ACCESS_DENIED)
    else Hợp lệ
        BE->>BQ: dry-run
        BQ-->>BE: ≈ 296 MiB (> 200 MiB)
        BE-->>FE: blocked (COST_LIMIT)
    end
    BE->>BE: Ghi nhật ký lượt bị chặn
    FE-->>L: Lý do từ chối + nút gợi ý thu hẹp
    L->>FE: Bấm "Giới hạn trong 1 tháng"
    FE->>BE: POST /query/plan (cùng conversation_id)
    BE-->>FE: ready → executing → completed
```

---

## 7. Luồng 5 — Quản trị của `Admin` (Schema, Nhật ký truy vấn & Chi phí quét)

**Nhân vật:** Chị Hoa (`admin`) · **Story:** US-18 → US-23

| Bước | Người dùng | Hệ thống | Giao diện |
| :-: | :--- | :--- | :--- |
| 1 | Đăng nhập | `GET /auth/me` → `role = "admin"` | Thanh điều hướng hiển thị thêm mục **Quản trị** (Analyst không thấy) |
| 2 | Vào **Nhật ký truy vấn** | `GET /logs` — tối đa 50 dòng/trang, mới nhất trước | Bảng: thời điểm, người hỏi, vai trò, câu hỏi, SQL (đã lọc thông tin nhạy cảm), dung lượng ước tính / thực tế, trạng thái, người duyệt, mã lỗi |
| 3 | Lọc / xem trang tiếp | Gửi nguyên `next_cursor`; hết dữ liệu khi `next_cursor = null` | Nút "Tải thêm" |
| 4 | Xem tổng quan chi phí | Tổng hợp từ nhật ký: tổng dung lượng quét, số lượt bị chặn, số lượt cần duyệt | Thẻ số liệu đầu trang |
| 5 | Vào **Quản lý Schema** | Danh sách bảng/cột với tên & mô tả tiếng Việt, giá trị mẫu, trạng thái cho phép | Bảng có ô chỉnh sửa và công tắc "Cho phép Agent sử dụng" |
| 6 | Sửa mô tả tiếng Việt của cột `sale_price`, tắt cột `users.email` | Lưu vào `schema_metadata` (`business_name_vi`, `description_vi`, `is_allowed`) | Thông báo "Đã lưu"; lượt hỏi tiếp theo của Agent dùng mô tả mới |
| 7 | Vào **Cấu hình ngưỡng** | Đọc/ghi `system_settings`: `hitl_threshold_bytes`, `max_bytes_billed`, `low_stock_threshold` | Ô nhập theo MiB, hiển thị kèm số byte |
| 8 | Vẫn dùng chức năng hỏi đáp | Như `analyst` (PRD §3) | Trang hỏi đáp như Luồng 1–4 |

```mermaid
flowchart LR
    A[Đăng nhập Admin] --> B{Chọn chức năng}
    B --> C[Nhật ký truy vấn]
    B --> D[Quản lý Schema]
    B --> E[Cấu hình ngưỡng]
    B --> F[Hỏi đáp như Analyst]
    C --> C1[Lọc theo người dùng, trạng thái, thời gian]
    C1 --> C2[Xem chi tiết SQL, dung lượng quét, người duyệt]
    D --> D1[Sửa tên và mô tả tiếng Việt]
    D --> D2[Bật hoặc tắt cột cho Agent]
    D --> D3[Thêm ví dụ mẫu câu hỏi và SQL]
    E --> E1[Ngưỡng duyệt HITL 50 MiB]
    E --> E2[Trần chặn 200 MiB]
    E --> E3[Ngưỡng sắp hết hàng 10 đơn vị]
```

> ⚠️ **Lưu ý phạm vi:** `api_spec.md` hiện mới có `GET /logs` cho Admin. Các bước 5–7 (quản lý schema, cấu hình ngưỡng) **chưa có endpoint** — ghi nhận tại **G-01** (Mục 8).

---

## 8. Khoảng trống cần bổ sung vào Hợp đồng Kỹ thuật (Gaps)

| Mã | Khoảng trống | Ảnh hưởng | Đề xuất | Người xử lý |
| :--- | :--- | :--- | :--- | :--- |
| **G-01** | `api_spec.md` chưa có endpoint quản lý schema (`schema_metadata`) và cấu hình ngưỡng (`system_settings`) | Không dựng được Luồng 5 bước 5–7, trong khi PRD §3 và §4 (P0 mục 5) yêu cầu Admin quản lý schema | Bổ sung `GET/PATCH /admin/schema` và `GET/PATCH /admin/settings` (chỉ `admin`) | Vũ |
| **G-02** | `api_spec.md` chưa có trạng thái "hết hạn duyệt" trong khi `data_model.md` §6.2 có `hitl_approvals.expires_at` (15 phút) | Giao diện không biết hiển thị gì khi thẻ duyệt hết hạn | Thống nhất: hết hạn → `cancelled` kèm lý do, hoặc thêm trạng thái `expired` | Vũ, Mai |
| **G-03** | `GET /logs` chưa có tham số lọc (người dùng, trạng thái, khoảng thời gian) | Admin khó tra cứu khi log nhiều | Bổ sung tham số lọc tùy chọn | Vũ |
| **G-04** | Chưa có endpoint thống kê chi phí tổng hợp cho Admin | Bước 4 Luồng 5 phải tự cộng ở giao diện | P0: giao diện tự tổng hợp trên trang đã tải; P1: thêm endpoint thống kê | Vũ, Hân |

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
