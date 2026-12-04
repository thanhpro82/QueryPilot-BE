# QueryPilot hoạt động thế nào?

Một Analyst hỏi **“Quý 3/2025 có bao nhiêu đơn hàng?”**. Để trả lời đúng, hệ thống cần hiểu “đơn hàng” được đếm ở đâu, biết Analyst được đọc gì, kiểm tra dung lượng quét và chỉ hiển thị kết quả BigQuery thực sự trả về. Ba sơ đồ dưới đây mô tả thiết kế mục tiêu của issue #3.

![Kiến trúc tổng thể QueryPilot](images/01-kien-truc.png)

## Schema là gì, vì sao chọn LlamaIndex?

Schema mô tả cấu trúc dữ liệu. Trong TheLook, một dòng của bảng **orders** đại diện cho một đơn hàng. Cột **order_id** nhận diện đơn và **created_at** cho biết thời điểm tạo đơn. Một dòng của **order_items** chỉ đại diện cho một mặt hàng trong đơn. Nếu một đơn có ba mặt hàng, đếm dòng ở bảng thứ hai sẽ cho ba thay vì một. Định nghĩa nghiệp vụ trong glossary giúp xác định cách tính, còn schema cho biết cách viết phép tính đó trên kho.

Theo thiết kế, nhóm chuẩn bị mô tả bảng/cột, thuật ngữ tiếng Việt và ví dụ câu hỏi–SQL đã duyệt. Mỗi mô tả được biểu diễn bằng một vector số để tìm các nội dung gần nghĩa. PostgreSQL với phần mở rộng **pgvector** lưu và tra cứu các vector. Khi nhận câu hỏi, **LlamaIndex** truy xuất mô tả liên quan trong phạm vi quyền của người hỏi và cung cấp chúng cho mô hình ngôn ngữ (LLM). Việc lấy tài liệu trước khi sinh câu trả lời gọi là **RAG**. Cách này giúp câu “bao nhiêu đơn” tìm đúng orders ngay cả khi người dùng không biết tên bảng. Nhóm phải cập nhật chỉ mục khi schema đổi và đánh giá xem hệ thống có chọn đúng bảng, cột và ví dụ hay không. [Tài liệu LlamaIndex về RAG](https://developers.llamaindex.ai/python/framework/understanding/rag/)

## Vì sao cần LangGraph?

**LangGraph điều phối thứ tự công việc.** Mỗi nút thực hiện một việc như tìm schema, sinh SQL hoặc kiểm tra quyền. Điều kiện chuyển nút quyết định nên hỏi lại, chờ duyệt, thực thi hay dừng. Một lượt có trạng thái gồm chủ sở hữu, mã hội thoại, mã truy vấn, phiên bản SQL, số byte dự kiến và quyết định duyệt. Checkpoint lưu trạng thái tại điểm tạm dừng để người dùng có thể quay lại duyệt đúng phiên bản. Đánh đổi là backend phải quản lý phiên bản và chống chạy trùng khi client gửi lại yêu cầu. [Tài liệu LangGraph](https://docs.langchain.com/oss/python/langgraph/overview)

## Một câu hỏi đi qua hệ thống ra sao?

1. **Next.js và Supabase Auth.** Người dùng đăng nhập, giao diện nhận JWT rồi gửi câu hỏi tới FastAPI. Backend xác minh token và lấy vai trò từ metadata do server quản lý. REST dùng để gửi yêu cầu, SSE chuyển trạng thái xử lý về giao diện.
2. **LangGraph, LlamaIndex và LLM.** Agent lấy schema phù hợp và tạo SQL dự kiến. Với câu hỏi trên, phép tính là đếm đơn có thời điểm tạo từ đầu ngày 01/07 đến trước ngày 01/10/2025 theo UTC. Nếu chỉ hỏi “quý 3” và hội thoại chưa xác định năm, agent có thể hỏi lại trước khi lập kế hoạch.
3. **sqlglot và BigQuery dry-run.** Backend phân tích SQL thành cây cú pháp, kiểm tra thao tác đọc và danh sách bảng/cột được phép. SQL đạt kiểm tra mới được gửi tới BigQuery để ước tính bytes. Dưới 50 MiB được chạy thẳng, từ 50 đến hết 200 MiB phải duyệt, trên 200 MiB bị chặn. MiB là đơn vị dung lượng, bằng 1.048.576 byte. Người dùng sửa SQL thì hệ thống kiểm tra quyền và ước tính lại cho phiên bản mới.
4. **BigQuery và Supabase Postgres.** BigQuery chạy truy vấn trên kho nhóm `querypilot-data01.thelook_ecommerce_dw` với trần bytes. Postgres lưu hội thoại, phiên bản SQL, người duyệt và nhật ký. Backend lọc đầu ra trước khi trả bảng, biểu đồ nếu phù hợp và diễn giải. Cả Analyst và Admin đều chịu giới hạn truy cập dữ liệu nhạy cảm trong chat.

![Trình tự hỏi, duyệt và chạy](images/02-hoi-va-duyet.png)

## Nếu mạng ngắt sau khi người dùng bấm chạy?

Trong thiết kế, backend lưu mã job trước khi gửi truy vấn. Khi kết nối trở lại, backend tra BigQuery bằng đúng mã đó để xác định kết quả và cập nhật audit. Điều này tránh tính nhầm một lần mất phản hồi thành một truy vấn thất bại và giúp hạn chế chạy lại tốn phí.

![Ghi audit và khôi phục theo mã job](images/03-audit.png)

## Vũ có thể báo cáo PO trong 30 giây

> Người dùng hỏi số liệu bằng tiếng Việt. QueryPilot dùng định nghĩa nghiệp vụ và schema được phép để đề xuất SQL, kiểm tra quyền và ước tính chi phí quét trước khi chạy. Người dùng được xem và duyệt truy vấn lớn. Số liệu lấy từ BigQuery của nhóm, còn lịch sử và người duyệt được lưu để truy vết. Sprint 1 đã xác minh FastAPI chạy local và dry-run trên BigQuery thật. Luồng hỏi đáp đầy đủ, phục hồi job và audit qua Supabase thật vẫn cần kiểm thử đầu cuối.

Ví dụ quý 3 ở trên diễn giải luồng mục tiêu. Phép thử đã chạy trên kho thật là dry-run đếm order_id trong orders, cho ước tính 1.000.960 byte tại thời điểm đo. Số byte thay đổi theo dữ liệu và SQL. [Nguồn sơ đồ Mermaid](../../architecture_diagram.md) · [Quy tắc an toàn](../../safety_and_hitl.md) · [Hợp đồng API](../../api_spec.md)
