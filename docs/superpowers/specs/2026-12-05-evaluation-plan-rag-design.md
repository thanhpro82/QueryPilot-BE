# #4 · Thiết kế kế hoạch đánh giá và tầng truy xuất schema, few-shot
Issue #4 bàn giao hai tài liệu: docs/evaluation_plan.md và docs/rag_design.md. Phạm vi là tài liệu, chưa có mã nguồn. Bộ 50 câu hỏi đầy đủ, bộ chấm tự động và lớp truy xuất thuộc Sprint 2 và Sprint 3.

Quyết định đã chốt với người phụ trách:
- Kế hoạch đánh giá định nghĩa cấu trúc 50 câu và có khoảng 15 câu hạt giống kèm đáp án chuẩn.
- Hợp đồng giao diện với Context Adapter của Vũ (#18) viết bằng kiểu Python ngay trong tài liệu, không thêm mã vào src/.
- Thiết kế truy xuất là tài liệu hợp đồng riêng docs/rag_design.md.

Ràng buộc từ tài liệu đang hiệu lực:
- Đáp án chuẩn dùng tên bảng đầy đủ querypilot-data01.thelook_ecommerce_dw vì bộ kiểm tra nguồn của adapter so khớp project và dataset.
- Cột giá vốn và cột thông tin cá nhân bị chặn trong chat cho cả hai vai trò. M12–M14 chỉ xuất hiện như ca ACCESS_DENIED cho tới khi Q-01 thay đổi.
- Trạng thái và mã lỗi dùng đúng tên trong api_spec.md. Ngưỡng 52.428.800 và 209.715.200 byte theo safety_and_hitl.md.
- Công thức chỉ số theo business_glossary.md (PR #17). Nếu PR đó đổi công thức khi hợp nhất thì đáp án chuẩn cập nhật theo.
- Kho vector dùng hai bảng schema_metadata và few_shot_examples trong data_model.md, không thêm bảng.

Nguyên tắc trình bày: mỗi tài liệu chỉ trả lời đúng câu hỏi của tên file. Lịch thực hiện để ở delivery_plan.md, test hợp đồng API duyệt, sửa, hủy để ở #18, chỉ số chất lượng truy xuất chỉ định nghĩa trong evaluation_plan.md.

Kiểm chứng giá trị của từng thành phần bằng thí nghiệm so sánh bốn cấu hình: toàn bộ schema trong prompt, truy xuất schema, thêm ví dụ mẫu, thêm tự sửa lỗi. Lược đồ chỉ 78 cột nên cấu hình đưa toàn bộ schema là mốc so sánh bắt buộc.

Ca biên đã xử lý: câu hỏi nối tiếp do Planner viết lại thành câu độc lập; kỳ thời gian tương đối bị loại khỏi EX vì kết quả đổi theo ngày chạy; tồn kho thấp đếm bằng COUNTIF rồi HAVING để giữ cặp đã về 0; câu hỏi đánh giá không được trùng ví dụ mẫu, kiểm tra bằng cosine từ 0,95; LlamaIndex PGVectorStore không dùng vì tự quản lý bảng riêng và làm lệch nguồn sự thật.

Câu hỏi mở: mã lỗi cho câu lệnh không phải SELECT (O-01), nhà cung cấp embedding (R-01), cách đánh dấu dòng cần nhúng lại (R-02).
