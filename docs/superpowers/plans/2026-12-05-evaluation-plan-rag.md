# Kế hoạch thực hiện #4
1. Tách nhánh docs/evaluation-plan-rag từ develop mới nhất. Đọc PRD, delivery_plan, data_model, api_spec, safety_and_hitl, architecture_diagram, ADR 001, adapter src/querypilot/warehouse.py và business_glossary.md của PR #17.
2. Viết docs/evaluation_plan.md: phương pháp EX kiểu Spider, quy tắc chuẩn hóa kết quả, cấu trúc 50 câu, câu hỏi hạt giống kèm đáp án chuẩn, bộ an toàn SAF, bộ HITL và chỉ tiêu nghiệm thu đề xuất.
3. Viết docs/rag_design.md: lưu trữ trên pgvector, danh sách chặn phía server, luồng truy xuất, hợp đồng ContextRetriever với #18 và chỉ số chất lượng truy xuất.
4. Kiểm chứng tĩnh mọi đáp án chuẩn bằng sqlglot (dialect bigquery):
   - đúng một câu SELECT hoặc WITH;
   - tên bảng đầy đủ, cột có trong data_model.md mục 3.3;
   - không có cột bị chặn;
   - có created_ym khi lọc thời gian trên bảng phân vùng.
   Chạy thêm một bản sai cố ý làm đối chứng âm.
5. Đối chiếu trạng thái, mã lỗi và ngưỡng với api_spec.md và safety_and_hitl.md. Chạy import và ruff cho đoạn mã giao diện.
6. Cập nhật docs/README.md, data_model.md mục 8, WORKLOG.md và JOURNAL.md. Mở PR vào develop kèm Closes #4.
7. Việc còn lại cho Sprint 2: đo dry_run từng đáp án chuẩn trên BigQuery, mở rộng đủ 50 câu, triển khai lớp truy xuất và chạy bộ đánh giá thủ công.
