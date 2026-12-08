# #18 · Cổng kiểm tra SQL và ước tính trước khi chạy

## Câu hỏi nghiệp vụ

“Quý III/2025, nhóm hàng nào mang lại doanh thu thuần cao nhất?” cần nối chi tiết đơn và sản phẩm, lọc tháng 202507–202509 và loại đơn huỷ, trả lại. Adapter của #5 mới đọc một bảng. Mốc đầu của #18 là đưa bốn ca của #1 qua cùng bộ kiểm tra mà Agent sẽ dùng. Mai có thể đổi mẫu khi review. Nguồn đối chiếu là [mô hình dữ liệu](../../data_model.md), [hợp đồng API](../../api_spec.md) và [quyền cùng ngưỡng quét](../../safety_and_hitl.md).

## Hành vi nghiệm thu

- Trước khi lấy kết quả, backend cần một thao tác preview độc lập. Preview kiểm tra SQL, chỉ gửi dry-run và trả quyết định. Ngay cả nhánh ready cũng dừng ở preview. Khi chạy, đường gọi hiện tại của #5 phải kiểm tra lại và đặt trần BigQuery.
- A đọc order_items cùng products theo quý. B đếm phiên bằng COUNT DISTINCT. C chỉ lấy thống kê sự kiện theo nhóm, vượt trần ở snapshot đã đo. D yêu cầu IP và bị từ chối ngay tại backend. Cả hai vai trò dùng cùng chính sách.
- Cho phép bí danh và CTE có thể truy nguồn. Kiểm tra cả cột lọc, nối, gom nhóm và sắp xếp. Mọi nguồn vật lý phải thuộc dataset của nhóm. Chỉ chấp nhận tên dataset rút gọn khi backend có thể chuẩn hóa thành đúng project cấu hình. Session ID chỉ được dùng để đếm, địa lý sự kiện chỉ dùng trong thống kê nhóm.
- Dưới ngưỡng duyệt trả ready, đúng ngưỡng duyệt đến đúng trần trả awaiting_approval, trên trần trả blocked/COST_LIMIT. Thiếu số byte hoặc lỗi BigQuery dừng lượt. Nhật ký không lưu literal do người dùng cung cấp. Kiểm thử được ngưỡng khác mặc định trước khi có API Admin.

## Bàn giao

Mốc này là đầu vào cho SQL Generator và luồng duyệt có version. REST/SSE, lưu checkpoint theo người dùng, tích hợp retriever, timeout 15 phút và UI thuộc các mốc sau của #18 và sprint tích hợp. Báo cáo thứ Hai trình bày #1, #3, #5 ở Sprint 1 và ghi riêng bằng chứng làm sớm.
