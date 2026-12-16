# Kiến trúc chi tiết P1 · 15/12/2026

Mục tiêu là giải thích hành vi đã có trên BE e3bdd56, FE 0699435 và các cổng duyệt cho mentor. Không sửa sản phẩm. Đầu ra gồm bản HTML chiếu 16:9, nguồn Mermaid và dữ liệu đo tổng hợp.

1. Đối chiếu API, LangGraph, Warehouse, kho mẫu, trigger 009 và trạng thái FE. Tách từng lượt, phiên, cache, điều kiện duyệt chạy và duyệt mẫu.
2. Đo usage thật ở bước sinh SQL trên cùng 6 câu chuẩn. A đưa context vào user như trước #54, B đưa vào system như hiện tại. Ghi prompt, cached, completion. Không tính giá tiền khi chưa có đơn giá.
3. Chọn mẫu xuất hiện nhiều nhất trong top 3 của 6 câu, bỏ mẫu trong bộ nhớ và đối chiếu kết quả với bộ chuẩn trên các câu bị ảnh hưởng. Chỉ chạy SELECT được Warehouse cho phép tự chạy sau dry-run, lưu audit cục bộ. Không ghi Supabase, không huấn luyện. Phân biệt kết quả thử nhỏ và bằng chứng lịch sử.
4. Kiểm tra nhãn, cạnh, dấu tiếng Việt, số trang in và đường dẫn. Ghi nhận giả định và giới hạn trong tài liệu.
