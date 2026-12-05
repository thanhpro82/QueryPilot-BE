# Báo cáo kiến trúc QueryPilot · Từ câu hỏi nghiệp vụ đến truy vấn được duyệt

**Ngày đối chiếu 04/12/2026 · Tech Lead Vũ · Sprint 1 · Issue #3 và #5**

## 1. Quyết định kiến trúc và giá trị cho PO

Một Analyst hỏi “Quý 3/2025 có bao nhiêu đơn hàng?”. Để trả lời đáng tin, hệ thống phải chọn đúng đơn vị đếm, xác định người hỏi được đọc gì, giới hạn lượng dữ liệu quét và lưu đủ thông tin để giải thích con số sau này. QueryPilot vì vậy tách việc **đề xuất SQL** khỏi **cho phép thực thi SQL**. Agent đề xuất cách tính. Backend quyết định truy vấn có được chạy. BigQuery tính số liệu trên kho của nhóm.

Mốc đã kiểm chứng là backend nền tảng và một dry-run thật. Sơ đồ bên dưới mô tả cả kiến trúc đích để FE, BE và Data xây các phần song song. Bảng nghiệm thu ở mục 8 ghi rõ mức bằng chứng của từng phần.

![Kiến trúc mục tiêu theo trách nhiệm của hai dev](images/01-kien-truc.png)

*Mũi tên chính biểu thị một thành phần gọi sang thành phần kế tiếp. Đường nét đứt biểu thị phụ thuộc xác thực, tra cứu hoặc lưu trữ. Các tầng BE là ranh giới trách nhiệm trong cùng ứng dụng FastAPI; sơ đồ không yêu cầu triển khai mỗi ô thành một dịch vụ mạng.* [Nguồn Mermaid của bốn sơ đồ](../../architecture_diagram.md)

## 2. Đọc sơ đồ từ trên xuống

| Tầng và người phụ trách | Nhận gì → giao gì | Lý do đặt trách nhiệm ở đây |
|---|---|---|
| **Giao diện · Hân** | Next.js nhận câu hỏi, quyết định duyệt/hủy và phản hồi. Recharts dựng biểu đồ từ chart_spec khi có dữ liệu phù hợp. | Người dùng phải thấy SQL và chi phí trước khi duyệt. Nút bấm thể hiện ý định của người dùng, còn BE kiểm tra lại quyền. |
| **API client · Hân** | Gắn JWT, gọi REST, đọc sự kiện SSE, chuyển snapshot thành trạng thái UI. | FE có thể dùng cùng contract cho mock và API thật. Sau mất mạng, client đọc snapshot hiện hành để phục hồi màn hình. |
| **API · Vũ** | FastAPI nhận request, Pydantic kiểm tra cấu trúc, Supabase Auth xác minh token. API chuyển user và vai trò đã xác minh cho service. | Tập trung điểm kiểm tra danh tính và chuẩn lỗi cho cả chat, lịch sử và màn Admin. |
| **Application service · Vũ** | Theo dõi chủ hội thoại, query_id, trạng thái và phiên bản SQL. LangGraph điều phối các bước và lưu checkpoint khi phải hỏi lại hoặc chờ duyệt. | Một lượt hỏi có thể kéo dài qua nhiều request. Chỉ lưu trạng thái trong trình duyệt sẽ không đủ để tiếp tục lượt đã duyệt. |
| **Truy xuất và sinh SQL · Mai phụ trách RAG, Vũ tích hợp** | LlamaIndex tìm mô tả schema và ví dụ phù hợp trong phạm vi quyền. LLM dùng ngữ cảnh đó để đề xuất SQL. | Lựa chọn đúng bảng và độ chi tiết của dữ liệu quyết định phép tính. Việc tìm được tài liệu liên quan vẫn cần kiểm tra SQL đầu ra. |
| **Chính sách nghiệp vụ · Vũ** | Kiểm tra SQL bằng sqlglot, đối chiếu bảng/cột, phiên bản và chủ sở hữu. Áp ngưỡng lên số byte do adapter trả về. | Một chính sách dùng chung cho SQL do Agent sinh, SQL sửa bằng tay và yêu cầu thực thi gửi lại. |
| **Adapter và lưu trữ · Vũ tích hợp, Mai quản lý mô hình dữ liệu** | BigQuery adapter cung cấp ước tính và kết quả job. Supabase Postgres lưu dữ liệu vận hành, pgvector phục vụ truy xuất tài liệu. | Tách quy tắc quyết định khỏi thao tác mạng giúp test các biên chi phí và lỗi dịch vụ mà không cần chạy job thật. |

Hai dev bàn giao tại hợp đồng REST/SSE. Thành/PO nghiệm thu bằng tình huống nghiệp vụ và bằng chứng đầu cuối. [API](../../api_spec.md) · [Phân công trong delivery plan](../../delivery_plan.md)

## 3. Ba loại dữ liệu và trách nhiệm của Agent

- **Dữ liệu kinh doanh** nằm ở BigQuery, dataset `querypilot-data01.thelook_ecommerce_dw`, vùng US. Bảy bảng là orders, order_items, products, inventory_items, distribution_centers, users và events. Có bảng trong kho chưa đồng nghĩa Agent được truy vấn bảng đó.
- **Schema** mô tả bảng, cột, kiểu dữ liệu và quan hệ. Glossary bổ sung nghĩa nghiệp vụ. Một dòng orders đại diện cho một đơn; một dòng order_items đại diện cho một mặt hàng trong đơn. Đếm dòng sau khi join hai bảng có thể nhân số đơn lên. Thiết kế RAG dùng metadata đã duyệt, ví dụ SQL và pgvector để tìm ngữ cảnh cho câu hỏi tiếng Việt. Khi đổi schema hoặc định nghĩa chỉ số, Mai cập nhật tài liệu truy xuất và đánh giá lại các câu hỏi chịu ảnh hưởng.
- **Dữ liệu vận hành** gồm phiên, trạng thái, phê duyệt và audit ở Supabase Postgres. Supabase Auth cấp JWT. Chỉ backend dùng thông tin xác thực dịch vụ cho audit và BigQuery. Analyst và Admin đều chịu giới hạn PII và giá vốn khi chat; Admin có thêm quyền quản trị theo chính sách.

LangGraph trả lời câu hỏi “bước nào được chạy tiếp?”. LlamaIndex giải quyết “tài liệu nào cần đưa cho mô hình?”. LLM đề xuất cách viết SQL. sqlglot phân tích cây cú pháp để backend đánh giá câu lệnh. Tách bốn nhiệm vụ giúp Vũ định vị lỗi: sai số đơn dù SQL hợp lệ cần kiểm tra nghĩa chỉ số và schema; sai quyết định cho chạy cần kiểm tra policy và trạng thái. [ADR của nhóm](../../adr/001-tech-stack-and-security.md)

## 4. Theo dõi một lượt hỏi từ đầu đến cuối

![Luồng hỏi và duyệt](images/02-hoi-va-duyet.png)

1. Người dùng đăng nhập, FE gửi câu hỏi và JWT qua `POST /api/v1/query/plan`. BE dựng trạng thái cho đúng người và hội thoại. FE nhận query_id và theo dõi tiến trình qua SSE.
2. Với câu hỏi ví dụ, Agent xác định bảng orders, trường thời gian đặt đơn và khoảng từ đầu 01/07 đến trước 01/10/2025 theo UTC. Nếu câu hỏi chỉ nói “quý 3” và hội thoại chưa có năm, Agent hỏi lại. Ví dụ này mô tả luồng mục tiêu; số liệu trả lời cần đến từ job thực thi.
3. Agent đề xuất SQL. Backend kiểm tra cú pháp, quyền và nguồn dữ liệu trước dry-run. Yêu cầu đọc email bị chặn ngay ở lớp quyền. Lỗi schema có thể sửa tối đa một lần theo thiết kế; SQL đã sửa phải qua lại bước kiểm tra.
4. BigQuery trả số byte ước tính. Backend lưu SQL, phiên bản và quyết định. FE hiện preview. Ở trạng thái chờ duyệt, người sở hữu có thể sửa, hủy hoặc xác nhận. Sửa tạo phiên bản mới và làm mất hiệu lực quyết định cũ.
5. Khi gọi execute, BE kiểm tra chủ sở hữu, trạng thái và phiên bản; lưu dấu vết trước khi gửi job với trần bytes. Sau khi có kết quả, BE lọc đầu ra rồi trả columns, rows, chart_spec và insight. Nếu dữ liệu rỗng, FE vẫn hiển thị kết quả rỗng hợp lệ.
6. Khi kết nối FE gián đoạn, client đọc snapshot rồi nối lại stream nếu lượt đang xử lý. Snapshot completed chứa SQL đã thực thi, phiên bản và bytes ước tính để FE mở lại lịch sử sau reload.

## 5. Bảng quyết định an toàn

| Tình huống | Quyết định của backend | Người dùng thấy gì? |
|---|---|---|
| Token sai hoặc truy vấn ngoài quyền | Dừng trước khi truy vấn dữ liệu. Role lấy từ phía server. | Yêu cầu đăng nhập lại hoặc thông báo quyền truy cập. |
| Dry-run dưới 52.428.800 byte | ready, có thể thực thi sau kiểm tra. | SQL và trạng thái thực thi. |
| Từ 52.428.800 đến hết 209.715.200 byte | awaiting_approval, yêu cầu đúng chủ sở hữu duyệt đúng phiên bản. | SQL, số byte, sửa/duyệt/hủy. |
| Trên 209.715.200 byte | blocked, ghi lý do chi phí. | Đề nghị thu hẹp kỳ hoặc phạm vi dữ liệu. |
| Dry-run lỗi, thiếu thống kê hoặc phiên bản đã cũ | Dừng, yêu cầu ước tính hoặc lấy lại trạng thái hợp lệ. | Lỗi hoặc preview mới. |

1 MiB bằng 1.048.576 byte. Ước tính là lượng quét, không phải kích thước bảng kết quả hay hóa đơn. Trần maximum_bytes_billed trên job là lớp bảo vệ bổ sung khi thực thi. Với ca kiểm thử vượt trần, dùng các cột được phép để truy vấn thực sự đi tới bước kiểm tra chi phí. [Chính sách an toàn và HITL](../../safety_and_hitl.md)

## 6. Khi có lỗi giữa hai dịch vụ

![Audit và phục hồi](images/03-audit.png)

BigQuery có thể đã nhận job ngay trước khi backend mất kết nối. Thiết kế yêu cầu ghi job_id ổn định trước khi gửi, sau đó đối soát bằng cùng mã để phân biệt “chưa biết kết quả” với “job đã thất bại”. Ghi audit trước thực thi thất bại thì dừng gửi job. Bản adapter #5 đã tạo job_id và ghi sự kiện, nhưng nhánh xử lý exception vẫn có thể ghi failed khi kết quả thực còn chưa rõ. Ca kiểm thử cần bổ sung là gửi thành công, mất phản hồi, người dùng bấm lại và cuối cùng chỉ có một job với kết quả đúng.

Audit cần đủ thông tin để trả lời ai hỏi, ai duyệt, phiên bản nào đã chạy, quét bao nhiêu và kết thúc thế nào. Schema audit của skeleton mới lưu một phần trường mục tiêu. Nội dung log, kết quả gửi tới LLM và insight đều phải tuân thủ chính sách dữ liệu nhạy cảm.

## 7. Phase triển khai và điểm bàn giao

| Mốc kế hoạch | Công việc giao nhau giữa hai dev | Bằng chứng PO có thể xem |
|---|---|---|
| **03–05/12 · Khóa spec** | Hân đối chiếu màn hình với payload. Vũ chốt quyền, ngưỡng, trạng thái và lỗi. Mai xác nhận schema và kỳ tính. | Cùng một câu hỏi có mock thành công, chờ duyệt và bị chặn. |
| **05–08/12 · Khung ứng dụng** | Hân nối đăng nhập và API nền tảng. Vũ nối Auth, audit, BigQuery và CI. | Trên môi trường tích hợp, xác nhận được danh tính, proof dry-run và bản ghi audit. |
| **09–14/12 · Agent P0** | Mai cung cấp truy xuất schema. Vũ nối LangGraph, phê duyệt và execute. Hân hoàn thiện SSE, kết quả và lịch sử. | Analyst hỏi → duyệt → nhận kết quả; Admin tra lại; người khác không mở được phiên. |
| **15–21/12 · Đánh giá và bàn giao** | Đo độ chính xác, kiểm tra lỗi, tự sửa SQL có giới hạn, khóa tính năng và chuẩn bị demo. | Báo cáo eval, demo, bằng chứng phục hồi và vận hành theo kế hoạch nhóm. |

### Các bước bên trong từng phase

| Phase | Thứ tự thực hiện và bàn giao | Điều kiện qua phase |
|---|---|---|
| Khóa spec | Mai và Hân thống nhất bảng, cột, cách tính → Vũ khóa JSON và policy → Hân dựng bộ mock theo cùng ví dụ | Review chéo BA, Data và API trên cùng các ca hỏi rõ, hỏi lại, chờ duyệt và bị chặn |
| Khung ứng dụng | Hân nối màn đăng nhập → API client gửi JWT → FastAPI xác minh → adapter kiểm tra BigQuery → ghi và đối chiếu audit | Chạy luồng nền tảng trên develop, lưu bằng chứng dịch vụ thật riêng với kết quả mock |
| Agent P0 | **09–11/12** ưu tiên câu hỏi → RAG → SQL → preview. **12–14/12** ưu tiên duyệt/sửa/hủy → execute → kết quả và audit. Đây là mốc chia việc đề xuất trong Sprint 2 | Hân và Vũ chạy E2E cho hai vai trò; Thành nghiệm thu bản deploy |
| Đánh giá và bàn giao | **15–17/12** hoàn thiện P1 → **17–18/12** đo độ chính xác và khóa tính năng → **19–21/12** ổn định bản deploy, đóng gói và demo | Mai bàn giao báo cáo eval; nhóm trình bày demo theo delivery plan |

### Trạng thái nghiệp vụ dùng khi nghiệm thu P0

![Trạng thái của một lượt truy vấn](images/04-trang-thai.png)

Hân dùng trạng thái để hiển thị hành động; Vũ kiểm tra lại điều kiện ở server. Khi cần làm rõ, FE gửi câu trả lời bằng lượt plan mới trong cùng hội thoại. Khi sửa SQL, FE chờ preview phiên bản mới. Khi gửi lại execute, BE đối chiếu chủ sở hữu, phiên bản và job đã lưu. Đây là hành vi mục tiêu để thiết kế test tích hợp.

## 8. Bằng chứng và điều kiện nghiệm thu

| Phần | Bằng chứng đã có đến lần đối chiếu | Việc còn cần chứng minh |
|---|---|---|
| FastAPI | Đã gọi healthz qua HTTP local; handler auth/me và test vai trò đã có. | Token thật từ Supabase của nhóm đến FE và BE. |
| BigQuery | Service account liệt kê được 7 bảng; dry-run thật qua adapter để đếm order_id từ orders ước tính **1.000.960 byte** tại thời điểm đo. | Chạy job được duyệt và xác minh IAM chỉ đọc. Số byte trên không đại diện cho ví dụ quý 3 hay mọi snapshot. |
| Validator và audit | Ruff và 20 test local đạt sau đổi dataset; dùng mock cho các biên chi phí và audit. Adapter hỗ trợ tập SQL hẹp trên orders, order_items và products. | Ghi log thật, lọc đầu ra, hỗ trợ các phép tính nghiệp vụ cần thiết, phục hồi job và kiểm thử quyền xuyên suốt. |
| Agent và giao diện | Có hợp đồng REST/SSE, sơ đồ checkpoint, HITL và kết quả. | LangGraph + LlamaIndex + FE chạy đầu cuối. API quản trị schema và ngưỡng đã được đặc tả ở mục G-01; triển khai và kiểm thử phân quyền thuộc giai đoạn P0. |

**Thông điệp cho PO:** Nhóm đã thống nhất cách kiểm soát một câu hỏi từ lúc đăng nhập đến lúc trả số liệu và đã kiểm chứng kết nối kho thật. Mốc nghiệm thu tiếp theo là cùng một tài khoản dùng giao diện hỏi, duyệt, nhận kết quả và tra được đúng lượt trong audit. Chỉ khi các bước ấy chạy liên tục trên môi trường tích hợp mới có bằng chứng cho toàn bộ hành trình.

[PR kiến trúc #14](https://github.com/thanhpro82/QueryPilot-BE/pull/14) · [PR backend #15](https://github.com/thanhpro82/QueryPilot-BE/pull/15) · [Báo cáo kiểm chứng backend](https://github.com/thanhpro82/QueryPilot-BE/blob/1fa41c5/docs/reports/issue-5/README.md)
