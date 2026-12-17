# 📄 Product Requirements Document (PRD) — QueryPilot (DATA-01)

- **Mã đề tài:** `DATA-01` — Khối dữ liệu tập trung
- **Tên sản phẩm:** **QueryPilot** — AI Agent Text-to-SQL Self-Service Analytics cho dữ liệu doanh nghiệp
- **Phiên bản:** `v1.0` (Khởi tạo ngày `03/12/2026`)
- **Hạn chót bàn giao / Bảo vệ:** `21/12/2026`
- **PM phụ trách:** Nguyễn Tuấn Thành

---

## 1. Bối cảnh & Nỗi đau Thực tế (Problem Statement)

Tại các doanh nghiệp có khối lượng giao dịch và danh mục dữ liệu lớn *(dự án sử dụng bộ dữ liệu thương mại điện tử `TheLook E-Commerce` gồm 7 bảng với hơn 3,2 triệu bản ghi trên Google BigQuery)*, nhân viên nghiệp vụ và quản lý cần tra cứu số liệu bán hàng, vận hành, tồn kho hàng ngày nhưng không biết viết SQL. Mọi yêu cầu ngoài báo cáo cố định đều phải chờ đội Data xử lý mất từ **1–3 ngày**.

Trong khi đó, nếu cho AI tự sinh SQL chạy thẳng trên Data Warehouse quy mô lớn mà thiếu lớp kiểm soát:
- Câu hỏi tiếng Việt đời thường hay mơ hồ, dễ sinh ra số liệu sai lệch giữa các lần hỏi.
- Một câu SQL viết chưa tối ưu có thể quét toàn bộ bảng lớn, làm đội chi phí quét dữ liệu (`bytes scanned`) hoặc ảnh hưởng tài nguyên chung.

---

## 2. Mục tiêu Sản phẩm (Product Goals)

Xây dựng ứng dụng web **QueryPilot** giúp nhân viên nghiệp vụ tự hỏi đáp dữ liệu bằng tiếng Việt tự nhiên một cách nhanh chóng, chính xác và có kiểm soát:

1. **Tự phục vụ từ Ngôn ngữ Tự nhiên:** Nhận câu hỏi tiếng Việt → tự lập kế hoạch truy vấn → sinh SQL đúng cấu trúc bảng → chạy trên kho dữ liệu **BigQuery** → trả về **Bảng số liệu + Biểu đồ trực quan + Lời diễn giải dễ hiểu**.
2. **Hội thoại Thông minh:** Ghi nhớ ngữ cảnh nhiều lượt hỏi liên tiếp trong cùng phiên làm việc và **chủ động hỏi lại** khi câu hỏi của người dùng còn mơ hồ.
3. **Quản trị & An toàn (HITL + Cost Control):** Ước tính trước dung lượng dữ liệu bị quét (`bytes scanned`); yêu cầu người dùng **xem SQL và bấm xác nhận (Human-in-the-Loop)** trước khi thực thi truy vấn trên dữ liệu lớn; cảnh báo hoặc chặn khi vượt ngưỡng cho phép.
4. **Theo dõi & Ghi Log Xuyên suốt:** Mọi truy vấn, câu SQL sinh ra, chi phí quét, trạng thái phê duyệt HITL và lỗi thực thi đều phải được ghi log tự động để kiểm tra và đánh giá chất lượng.

---

## 3. Vai trò Người dùng & Phân quyền (RBAC)

| Vai trò | Đối tượng | Quyền hạn cốt lõi |
| :--- | :--- | :--- |
| **`Analyst`** *(Người dùng nghiệp vụ)* | Nhân viên kinh doanh, vận hành, chuyên viên phân tích | - Đăng nhập, đặt câu hỏi tiếng Việt và trao đổi nhiều lượt trong phiên chat cá nhân.<br>- Xem câu SQL do Agent sinh ra, xem ước tính chi phí quét và bấm **Xác nhận / Hủy** trước khi chạy truy vấn lớn (HITL).<br>- **Chỉ có quyền đọc dữ liệu** (tuyệt đối không được thêm/sửa/xóa dữ liệu gốc).<br>- Xem bảng kết quả, biểu đồ, lời giải thích và gửi phản hồi đánh giá câu trả lời. |
| **`Admin`** *(Quản trị viên dữ liệu)* | Data Engineer, quản trị hệ thống | - Có quyền tra cứu như `Analyst`.<br>- Quản lý cấu hình schema (bảng/cột được phép truy vấn, mô tả ý nghĩa nghiệp vụ tiếng Việt, ví dụ mẫu few-shot).<br>- Cấu hình ngưỡng cảnh báo / giới hạn dung lượng quét dữ liệu.<br>- Theo dõi lịch sử truy vấn và thống kê chi phí quét của toàn hệ thống. |

---

## 4. Phân định Phạm vi: P0 (Cơ bản) vs P1 (Nâng cao) vs Cắt bỏ

Quỹ thời gian toàn dự án là **18 ngày (`03/12 → 21/12/2026`)**. Nhóm ưu tiên khóa chặt phần P0 chạy sống trên môi trường thật trước khi mở rộng sang P1.

### 🟢 P0 — Mức Cơ bản *(Bắt buộc sống và chạy ổn định trước `14/12/2026`)*
1. **Đăng nhập & Phân quyền 2 vai trò:** Xác thực người dùng qua Supabase Auth, phân tách rõ giao diện và quyền hạn giữa `Analyst` và `Admin`.
2. **Luồng Agent Text-to-SQL Cốt lõi (LangGraph + pgvector RAG):**
   - Nhận câu hỏi tiếng Việt, ghi nhớ ngữ cảnh hội thoại và hỏi lại khi câu hỏi thiếu thông tin.
   - Truy xuất đúng thông tin bảng/cột và ví dụ mẫu liên quan từ kho vector để sinh SQL đúng schema trên BigQuery.
   - Kiểm tra hợp lệ câu SQL (đảm bảo chỉ đọc dữ liệu) trước khi chạy.
3. **Cổng Duyệt HITL & Cảnh báo Chi phí Quét:**
   - Ước tính trước dung lượng dữ liệu quét (`bytes scanned`) cho mỗi câu truy vấn.
   - Hiển thị câu SQL kèm dung lượng ước tính để người dùng xác nhận trước khi chạy trên bảng lớn; cảnh báo/chặn khi vượt ngưỡng cho phép.
4. **Trả Kết quả Trực quan:** Trả đồng thời **Bảng dữ liệu + Biểu đồ (Recharts) + Lời giải thích tiếng Việt** trên giao diện Next.js.
5. **Ghi Log Truy vấn & Quản trị Schema:** Tự động lưu lịch sử mọi lượt hỏi đáp, câu SQL, dung lượng quét và trạng thái chạy; Admin quản lý được thông tin schema.
6. **Deploy Online:** Triển khai hoàn chỉnh lên Internet (Frontend trên Vercel, Backend trên Render/Railway).

### 🔵 P1 — Mức Nâng cao *(Thực hiện từ `14/12 → 18/12/2026`)*
1. **Multi-Agent Tự Sửa Lỗi SQL (Self-Correction):** Khi câu SQL chạy lỗi hoặc sai tên cột/cú pháp, nhánh Agent sửa lỗi tự động phân tích thông báo lỗi và thử viết lại câu SQL hợp lệ (giới hạn số lần thử lại để tránh lặp vô hạn).
2. **Chuẩn hóa Chỉ số Nghiệp vụ (Business Glossary v1.3 + Verified Few-shot RAG):** Chuẩn hóa tập công thức chỉ số kinh doanh tiếng Việt (`business_glossary.md` v1.3) kèm kho 41 ví dụ few-shot đã được BA kiểm duyệt và nhúng vào `pgvector`. *(Cập nhật Sprint 3: thay cho tầng `dbt` Semantic Model để giữ kiến trúc tinh gọn, tránh thêm tầng ETL trong quỹ thời gian 18 ngày.)*
3. **Bộ Đánh giá Độ Chính xác Tự động (Spider-like Eval):** Xây dựng tập câu hỏi tiếng Việt mẫu kèm kết quả chuẩn để đo lường khách quan chỉ số **Execution Accuracy**.
4. **Tự Tối ưu Prompt / Few-shot theo Phản hồi:** Thu nhận đánh giá đúng/sai của người dùng hoặc Admin để bổ sung các cặp câu hỏi – SQL tốt vào kho ví dụ mẫu.

### 🔴 Cắt bỏ — Không làm (Out-of-Scope)
- Không cho phép bất kỳ lệnh ghi, sửa, xóa hoặc thay đổi cấu trúc bảng nào trên kho dữ liệu.
- Không làm công cụ kéo-thả thiết kế Dashboard nhiều biểu đồ phức tạp kiểu BI truyền thống.
- Không mở rộng kết nối đa nguồn cơ sở dữ liệu ngoài kiến trúc chuẩn đã chốt cho dự án.

---

## 5. Tiêu chí Nghiệm thu Sản phẩm (Definition of Done)

- **Chạy thực tế trên Web:** Có đường link public hoạt động ổn định, đăng nhập thử được cả 2 tài khoản `Analyst` và `Admin`.
- **An toàn dữ liệu tuyệt đối:** 100% truy vấn làm thay đổi dữ liệu bị từ chối; 100% truy vấn vượt ngưỡng quét lớn đều kích hoạt bước xác nhận HITL hoặc cảnh báo vượt trần.
- **Độ chính xác đo được bằng con số:** Có báo cáo đánh giá độ chính xác thực thi SQL (`eval/results/report.md`) trên tập câu hỏi mẫu tiếng Việt.
- **Đầy đủ dấu vết & nhật ký:** Có log lịch sử truy vấn trong sản phẩm, kèm đầy đủ nhật ký phát triển tự động (`PROGRESS.md`, `.ai-log/`, `JOURNAL.md`, `WORKLOG.md`).

---

## 6. Đầu việc Chuyển giao cho Từng Vai trò Ngay Giai đoạn Mở màn (`03/12 – 05/12`)

Tài liệu PRD này khóa **mục tiêu sản phẩm, quyền hạn và phạm vi tính năng**. Domain dữ liệu và các đặc tả chi tiết do từng thành viên phụ trách xây dựng ngay trong giai đoạn đầu:
- **Mai (QA + Data/RAG):** Tìm kiếm, đánh giá và đề xuất bộ **Dataset lớn** phù hợp để chốt domain dự án, đẩy dữ liệu lên BigQuery, viết `docs/data_model.md`, thiết kế tầng truy xuất Schema & Few-shot RAG (*kế hoạch ban đầu dự kiến `LlamaIndex`; triển khai thực tế dùng trực tiếp `pgvector` qua Supabase PostgREST RPC — khớp `README.md` & `docs/rag_design.md` §5.1*) và lập `docs/evaluation_plan.md`.
- **Hân (BA + Frontend Dev):** Xây dựng trọn bộ tài liệu Phân tích Nghiệp vụ (**BA Docs**: `docs/user_stories.md` kèm Acceptance Criteria, `docs/user_journey.md` luồng hội thoại/hỏi lại/duyệt HITL, `docs/business_glossary.md` từ điển chỉ số nghiệp vụ tiếng Việt), phát triển giao diện `QueryPilot-FE` và phối hợp cùng Mai ở tầng semantic metrics.
- **Vũ (Tech Lead + DevOps):** Thiết kế kiến trúc hệ thống trong `docs/architecture_diagram.md`, ghi nhận quyết định kỹ thuật `docs/adr/`, khóa hợp đồng JSON giữa FE–BE tại `docs/api_spec.md` và quy tắc kiểm soát an toàn tại `docs/safety_and_hitl.md`.
- **Thành (PM):** Điều phối tiến độ 3 Sprint trên GitHub Project `#6`, kiểm soát chất lượng PR, nghiệm thu nghiệp vụ (UAT), phụ trách báo cáo/Slide/Demo và hỗ trợ gỡ nghẽn kỹ thuật cho các nhánh khi cần.
