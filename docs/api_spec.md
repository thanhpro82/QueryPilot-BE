# Hợp đồng FE–BE v1 · bản đề nghị review
Đường dẫn bên dưới dùng tiền tố /api/v1. JSON UTF-8, thời điểm UTC ISO 8601, ID là chuỗi opaque. Trừ healthz, mọi endpoint yêu cầu Authorization: Bearer <Supabase access token>. FE đăng nhập qua Supabase. Backend kiểm tra chủ sở hữu trên mọi tài nguyên hội thoại. Trường có dấu ? trong bảng là tùy chọn. Các endpoint Agent là hợp đồng bàn giao cho FE, #5 chỉ dựng nền tảng.

| Method và path | Body hoặc query | Thành công |
|---|---|---|
| GET /healthz | — | 200 {"status":"ok"} (liveness) |
| GET /auth/me | — | 200 {"id":"u1","email":"demo@example.org","role":"analyst"}; role là analyst hoặc admin |
| POST /query/plan | {"question":"Đếm đơn hàng","conversation_id":"c1"}; bỏ conversation_id ở lượt đầu | 202 {"query_id":"q1","conversation_id":"c1","status":"analyzing"} |
| GET /query/{query_id} | — | 200 snapshot mô tả bên dưới |
| GET /query/{query_id}/events | Accept: text/event-stream | 200 SSE |
| POST /query/{query_id}/revise | {"version":1,"sql":"SELECT COUNT(*) AS n FROM `querypilot-data01.thelook_ecommerce_dw.orders`"} | 202 snapshot analyzing; xử lý lại SQL, tăng version. Chỉ Admin; Analyst nhận 403 ACCESS_DENIED |
| POST /query/execute | {"query_id":"q1","version":1,"approved":true} | 202 snapshot executing; ready có thể gửi approved=false, awaiting_approval bắt buộc true |
| POST /query/{query_id}/cancel | {"version":1} | 200 snapshot cancelled khi ready hoặc awaiting_approval |
| GET /conversations | — | 200 {"items":[{"id":"c1","title":"Đếm đơn hàng"}]} chỉ phiên của user |
| GET /conversations/{id} | — | 200 {"id":"c1","turns":[]} với turns là snapshot theo thứ tự thời gian |
| POST /feedback | {"query_id":"q1","rating":"up"} | 204; up hoặc down, upsert theo user và query đã hoàn thành |
| GET /logs | cursor? chuỗi opaque; from?, to? ngày YYYY-MM-DD giờ Việt Nam; user_id? UUID | 200 {"items":[],"next_cursor":null}; admin, mới nhất trước |

## Snapshot và cách dựng mock
Mọi snapshot có query_id, conversation_id, question và status. Trạng thái quyết định phần còn lại.
- analyzing, generating_sql, executing, cancelled chỉ cần trường chung. FE hiển thị tiến trình hoặc đóng lượt.
- clarification thêm clarification_question (string). FE gửi câu trả lời như lượt plan kế tiếp cùng conversation_id.
- ready và awaiting_approval thêm sql, version (integer từ 1), estimated_bytes (integer), requires_approval (boolean). Ví dụ:

```json
{"query_id":"q1","conversation_id":"c1","question":"Đếm đơn hàng","status":"awaiting_approval","sql":"SELECT COUNT(*) AS n FROM `querypilot-data01.thelook_ecommerce_dw.orders`","version":1,"estimated_bytes":52428800,"requires_approval":true}
```

- completed luôn trả sql (string SQL đã thực thi), version (integer từ 1), estimated_bytes (integer không âm từ dry-run của đúng phiên bản) và result. Cùng bộ trường áp dụng cho GET /query/{query_id}, turns của GET /conversations/{id}, snapshot SSE và phản hồi execute lặp. FE có thể tải lại trang và hiển thị SQL cùng ước tính ban đầu. columns là danh sách tên cột theo thứ tự, mỗi row là object theo tên cột, giá trị chuỗi/số hữu hạn/boolean/null. Decimal và số nguyên ngoài miền an toàn của JavaScript trả chuỗi. chart_spec là null hoặc object có type (bar hoặc line), x, y trỏ đến cột trả về. Dữ liệu trống trả rows rỗng, chart_spec null.

```json
{"query_id":"q2","conversation_id":"c1","question":"Đếm đơn theo trạng thái","status":"completed","sql":"SELECT status, COUNT(*) AS orders FROM `querypilot-data01.thelook_ecommerce_dw.orders` GROUP BY status","version":1,"estimated_bytes":1000960,"result":{"columns":["status","orders"],"rows":[{"status":"Complete","orders":120}],"chart_spec":{"type":"bar","x":"status","y":"orders"},"insight":"Có 120 đơn hoàn tất trong kết quả mẫu."}}
```

- blocked hoặc failed thêm error theo cùng định dạng lỗi HTTP. Ví dụ:

```json
{"query_id":"q3","conversation_id":"c1","question":"Xem giá vốn","status":"blocked","error":{"code":"ACCESS_DENIED","message":"Bạn không có quyền xem cột này."}}
```

## SSE và retry
Dùng fetch với Bearer header. Mỗi event tên snapshot có id tăng dần theo query và data là JSON snapshot cùng schema với GET. Server gửi trạng thái hiện tại ngay khi kết nối. Đóng stream ở ready, awaiting_approval, clarification, cancelled, blocked, failed hoặc completed. FE kết nối lại sau execute/revise. Sau mất mạng đọc snapshot hiện hành rồi nối lại nếu đang xử lý.

```text
id: 1
event: snapshot
data: {"query_id":"q1","conversation_id":"c1","question":"Đếm đơn hàng","status":"generating_sql"}

```

Execute lặp lại cùng phiên bản trả snapshot hiện hành (200 nếu đã hoàn thành, 202 nếu đang chạy). Phiên bản lỗi thời trả 409. Kiểm tra quyền trước khi trả snapshot. Khi 401, FE làm mới session hoặc yêu cầu đăng nhập. Khi 429, dùng Retry-After nếu có.

## Audit và lỗi
Mỗi phần tử items của logs có query_id, conversation_id, user_id, user_email, role, question, sql, version, estimated_bytes, processed_bytes, status, approved_by, approved_by_email, job_id, error_code và created_at. user_email và approved_by_email là email tài khoản tra từ Supabase Auth phía server (null khi chưa duyệt, tài khoản đã xóa hoặc tra lỗi). Giá trị chưa phát sinh trả null. question và sql đã lọc nội dung nhạy cảm. next_cursor là string hoặc null.

Lỗi HTTP bọc trong {"error":{"code":"ACCESS_DENIED","message":"Quyền truy cập không hợp lệ."}}. 401 UNAUTHENTICATED, 403 ACCESS_DENIED, 404 NOT_FOUND (gồm tài nguyên người khác), 409 STALE_PLAN, 422 INVALID_REQUEST hoặc COST_LIMIT, 429 RATE_LIMITED, 500 INTERNAL_ERROR. Lỗi sau khi đã trả 202 được chuyển thành blocked (chính sách) hoặc failed (dịch vụ) qua snapshot. UI không bật nút chạy ở các trạng thái này. Với snapshot `blocked`, `error.message` là lời báo tiếng Việt nêu lý do cụ thể kèm gợi ý (lệnh ghi, dữ liệu nhạy cảm, dữ liệu Admin tắt, chi tiết phiên web, vượt trần kèm dung lượng ước tính và trần, câu ngoài phạm vi, câu bị bộ lọc an toàn chặn); FE hiển thị nguyên văn, không thay bằng câu chung.

## Duyệt, sửa SQL và phân trang
FE gửi version từ preview cuối cùng. Với trạng thái awaiting_approval, approved=false trả 409 APPROVAL_REQUIRED và giữ nguyên preview. Nếu sửa SQL, FE chờ preview mới từ revise rồi mới cho bấm chạy. Chỉ Admin được gọi revise (US-13 AC5, 11/12/2026): Analyst nhận 403 ACCESS_DENIED với message tiếng Việt, preview và version giữ nguyên để duyệt hoặc hủy; FE ẩn ô sửa SQL với Analyst. Khi chuyển sang executing, backend lưu approved_by từ JWT đối với lượt cần duyệt. Lượt chạy thẳng có approved_by=null. Gửi lại execute cho cùng job luôn dùng job_id đã lưu.

GET /logs trả tối đa 50 dòng mỗi trang. FE truyền nguyên next_cursor vào lần gọi sau, kèm lại đúng các tham số lọc. from và to là ngày YYYY-MM-DD theo giờ Việt Nam (UTC+7), gồm cả hai ngày; user_id lọc theo một tài khoản. Sai định dạng hoặc from sau to trả 422 INVALID_REQUEST (#40). Khi next_cursor=null thì đã hết dữ liệu. Ví dụ một dòng kết quả của Admin:

```json
{"items":[{"query_id":"q1","conversation_id":"c1","user_id":"u1","role":"analyst","question":"Đếm đơn hàng","sql":"SELECT COUNT(*) AS n FROM `querypilot-data01.thelook_ecommerce_dw.orders`","version":1,"estimated_bytes":52428800,"processed_bytes":52428800,"status":"completed","approved_by":"u1","job_id":"job1","error_code":null,"created_at":"2026-12-04T00:00:00Z"}],"next_cursor":null}
```

## Quản trị schema và ngưỡng P0 (G-01)

Các endpoint dưới đây dùng tiền tố /api/v1 và kiểm tra JWT ở backend. Thiếu hoặc sai token trả 401 UNAUTHENTICATED. Analyst nhận 403 ACCESS_DENIED. PATCH nhận application/json, chỉ chấp nhận trường được liệt kê và phải có ít nhất một thay đổi. Lỗi kiểu, trường lạ, body rỗng hoặc ngưỡng sai trả 422 INVALID_REQUEST kèm message tiếng Việt. Cập nhật hợp lệ được lưu nguyên tử; backend ghi người sửa từ JWT và thời gian UTC.

| Endpoint | Request | Response 200 |
|---|---|---|
| GET /admin/schema | Không có body | {"items":[{"id":"orders.status","table_name":"orders","column_name":"status","business_name_vi":"Trạng thái đơn","description_vi":"Trạng thái hiện tại của đơn hàng","sample_values":["Complete"],"is_allowed":true,"updated_by":null,"updated_at":null}]} |
| PATCH /admin/schema | {"id":"orders.status","description_vi":"Trạng thái của đơn theo TheLook"} | Bản ghi đã lưu, cùng cấu trúc một phần tử items của GET |
| GET /admin/settings | Không có body | {"hitl_threshold_bytes":52428800,"max_bytes_billed":209715200,"low_stock_threshold":3} |
| PATCH /admin/settings | {"hitl_threshold_bytes":41943040} | {"hitl_threshold_bytes":41943040,"max_bytes_billed":209715200,"low_stock_threshold":3} |
| GET /admin/users | Không có body | {"items":[{"id":"uuid","email":"an@cty.vn","role":"analyst","created_at":"2026-12-11T00:00:00Z","last_sign_in_at":null}]} |
| POST /admin/users | {"email":"an@cty.vn","password":"…","role":"analyst"} | 201, một phần tử items như GET |

Schema có id dạng chuỗi do server cấp. Bản ghi mô tả bảng có column_name=null. PATCH yêu cầu id và một hoặc nhiều trường business_name_vi (string), description_vi (string), sample_values (mảng chuỗi đã lọc dữ liệu nhạy cảm), is_allowed (boolean). id không tồn tại trả 404 NOT_FOUND. updated_by và updated_at là chuỗi hoặc null khi chưa từng sửa. Tắt bảng làm mất quyền dùng các cột của bảng. Lượt plan tiếp theo phải dùng metadata mới; execute kiểm tra lại quyền trước khi chạy. Chính sách bảo vệ PII và giá vốn là giới hạn của server: yêu cầu bật nguồn bị cấm trả 403 ACCESS_DENIED.

Settings nhận một hoặc nhiều trường số nguyên dương như phản hồi GET. Kiểm tra trên toàn bộ cấu hình sau khi ghép phần cập nhật: hitl_threshold_bytes phải nhỏ hơn hoặc bằng max_bytes_billed. low_stock_threshold tính theo đơn vị sản phẩm; 3 là mặc định theo quyết định O-03 của PM trong PR #19. FE đổi MiB sang byte trước khi gửi. Áp dụng cấu hình mới cho lượt plan kế tiếp và kiểm tra lại giới hạn đang hiệu lực trước execute.

Tài khoản (#41): Admin tạo tài khoản đã xác nhận email, đặt mật khẩu ban đầu và vai trò analyst hoặc admin. Vai trò lưu trong app_metadata nên người dùng không tự sửa được. Email chuẩn hóa chữ thường. Email sai định dạng, mật khẩu dưới 8 ký tự, vai trò khác, trường lạ hoặc email đã có tài khoản trả 422 INVALID_REQUEST kèm message tiếng Việt. Phản hồi không bao giờ chứa mật khẩu. Analyst gọi hai endpoint này nhận 403 ACCESS_DENIED.

## Duyệt ví dụ SQL từ phản hồi (BE #60, FE #16)

Tiền tố `/api/v1/admin/few-shot`. Bearer JWT bắt buộc. Chỉ Admin được dùng cả bốn API. Đề nghị FE dùng JSON dưới để mock trong khi chờ triển khai migration và backend.

| Phương thức | Đầu vào | Thành công |
| --- | --- | --- |
| GET /admin/few-shot | status = pending (mặc định), approved hoặc disabled. cursor tùy chọn. | 200, tối đa 50 phần tử, mới nhất theo thời điểm tạo và id. Gửi lại next_cursor nguyên văn cùng status. null khi hết. |
| POST /admin/few-shot/{id}/approve | UUID, không body. Chỉ pending. | 200, một item approved, is_verified=true sau khi tạo vector Qwen 1536 chiều. |
| POST /admin/few-shot/{id}/reject | UUID, không body. Chỉ pending. | 200, một item rejected, is_verified=false. Loại khỏi hàng chờ. |
| PATCH /admin/few-shot/{id} | Chỉ nhận {"is_verified":false} để tắt approved hoặc {"is_verified":true} để bật lại disabled. | 200, một item đã cập nhật. Không dùng PATCH để duyệt nháp hoặc khôi phục rejected. |

Ví dụ phản hồi GET (dữ liệu minh họa)

```json
{
  "items": [{
    "id": "00000000-0000-4000-8000-000000000060",
    "original_question": "Thế còn tháng 9 thì sao?",
    "question_vi": "Tháng 9 năm 2025 có bao nhiêu đơn?",
    "sql_query": "SELECT COUNT(DISTINCT order_id) AS so_don FROM `querypilot-data01.thelook_ecommerce_dw.orders` WHERE created_ym = 202509",
    "source": "feedback",
    "status": "pending",
    "is_verified": false,
    "created_by_email": "analyst@example.invalid",
    "feedback_withdrawn": false,
    "similar_example": {"question_vi": "Tháng 8 năm 2025 có bao nhiêu đơn?", "score": 0.89},
    "sample_rows": [{"so_don": 42}],
    "approved_by": null,
    "updated_at": "2026-12-14T00:00:00Z"
  }],
  "next_cursor": null
}
```

- Các API ghi trả trực tiếp một phần tử cùng cấu trúc như items[0]. source là curated, feedback hoặc admin (dữ liệu cũ). approved_by là UUID người duyệt hoặc null, updated_at là thời điểm ISO 8601. created_by_email và original_question có thể null. sample_rows là mảng tối đa 3 dòng đã lọc, có thể rỗng.
- FE dùng original_question nếu có, hiển thị thêm “Agent hiểu là” khi question_vi khác câu gốc. similar_example có thể null, score là cosine trong [-1, 1], chỉ để tham khảo. Không hiển thị vector. feedback_withdrawn=true báo người gửi đã rút lượt thích, không tự tắt mẫu đã duyệt.
- Với rating=up, mỗi tài khoản được gửi tối đa 5 lượt trong 60 giây trượt trên một tiến trình, kể cả lặp cùng query. Vượt ngưỡng trả 429 RATE_LIMITED kèm Retry-After (giây), không ghi phản hồi. Down vẫn được phép.
- POST /api/v1/feedback giữ body và 204 của P0. Chỉ xét lượt thích của chủ truy vấn completed có dữ liệu, quét dưới 50 MiB, còn hợp lệ theo quyền hiện tại và có câu độc lập. SQL trùng sau chuẩn hóa không tạo mẫu mới. Giữ nguyên literal. Nếu hết cache, gọi Qwen một lần để gợi ý. Lỗi gợi ý không chặn tạo pending. Chỉ mẫu đã duyệt và đang bật mới dùng cho RAG.
- Lỗi dùng error.code và error.message như P0. 401 UNAUTHENTICATED, 403 ACCESS_DENIED, 404 NOT_FOUND, 409 REVIEW_CONFLICT khi trạng thái không hợp lệ hoặc đã đổi (FE tải lại), 422 INVALID_REQUEST khi đầu vào không hợp lệ, 503 SERVICE_UNAVAILABLE khi dịch vụ duyệt chưa sẵn sàng. Duyệt lỗi không kích hoạt mẫu.


### Hồ sơ hiển thị & Cảnh báo tồn kho thấp

| Endpoint | Quyền | Đầu vào / Trả về |
| :--- | :--- | :--- |
| `GET /api/v1/auth/me` | Đã đăng nhập | Bổ sung trường `display_name` (chuỗi tối đa 80 ký tự từ `user_metadata.full_name`, hoặc `null` nếu chưa đặt). |
| `PATCH /api/v1/auth/me` | Đã đăng nhập | Body `{"display_name": "Nguyễn Thành"}` (1–80 ký tự, không rỗng). Cập nhật `user_metadata.full_name` trên Supabase Auth và trả về object `/auth/me` mới. |
| `POST /api/v1/admin/users` | Admin | Hỗ trợ thêm trường tùy chọn `display_name` (1–80 ký tự); danh sách `GET /api/v1/admin/users` trả thêm `display_name`. |
| `GET /api/v1/alerts/low-stock` | Đã đăng nhập | Tham số tùy chọn `?refresh=true` (cooldown 30s). Theo M16, `total_low_stock_products` đếm **cặp sản phẩm × kho** có tồn dưới `threshold`, gồm cả cặp hết hàng. `out_of_stock_products` đếm cặp có tồn bằng 0. Trả `top_categories` (tối đa 5), `sample_items` (tối đa 8) và `checked_at`. Cache 15 phút, đổi ngưỡng sẽ tính lại. |

- Cảnh báo dùng một truy vấn sau dry-run. Ngân sách là giá trị nhỏ nhất trong 50 MiB, trần quét và ngưỡng HITL trừ 1 byte. Không có bước duyệt riêng. Lượt cảnh báo chưa ghi vào nhật ký truy vấn chat nên số byte trong nhật ký này không bao gồm cảnh báo.
- Cả hai endpoint hồ sơ và cảnh báo yêu cầu phiên hợp lệ (401), quyền truy cập (403) và dịch vụ khả dụng (503). PATCH hồ sơ trả 422 khi tên không hợp lệ.
- GET cảnh báo trả 403 nếu cột cần thiết bị tắt, 422 `COST_LIMIT` nếu vượt ngân sách, 503 nếu không xác minh được chính sách hoặc kho lỗi và không có cache phù hợp. Khi kho lỗi, có thể nhận lại bản cũ cùng ngưỡng và ngân sách. Dùng `checked_at` để nhận biết thời điểm tính.

### Số đo trong GET /logs · 16/12/2026

Mỗi item có thể kèm step_metrics dạng mảng theo thứ tự thực hiện. Mỗi phần tử gồm step (planner, rag, sql_generation, sql_repair, estimate, revise, execute, recover hoặc insight), elapsed_ms (số không âm), gateway_calls và usage_calls (số lượt gọi và số lượt có thống kê), prompt_tokens, completion_tokens và cached_tokens (số nguyên không âm hoặc null). Tính token do gateway báo, gồm cả token embedding của bước rag nếu có. Embedding có thể chỉ có đầu vào. Cache đã nằm trong prompt_tokens. Nếu thiếu thống kê phải ghi rõ tổng chỉ là phần ghi nhận. Không có trường này hoặc mảng rỗng nghĩa là chưa có số đo. Các lần sửa cùng query_id được giữ riêng. Tổng elapsed_ms không bao gồm chờ HITL.
