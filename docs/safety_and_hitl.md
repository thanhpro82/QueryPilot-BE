# Chính sách an toàn và duyệt truy vấn
Nguồn mặc định là `querypilot-data01.thelook_ecommerce_dw`. Bảy bảng gồm orders, order_items, inventory_items, products, distribution_centers, users và events. Project tạo job lấy từ cấu hình. Khả năng đọc bảng công khai của Google không thay thế phân quyền trong ứng dụng.

1. Tài khoản dịch vụ chỉ có quyền tạo job và đọc nguồn được duyệt. Ưu tiên authorized views giới hạn cột khi nhóm có dataset quản trị riêng.
2. FastAPI xác minh JWT Supabase, lấy role từ metadata do server quản lý. RAG chỉ nhận metadata theo allowlist. Analyst và Admin đều bị chặn thông tin nhận diện, địa chỉ cá nhân, email, IP và giá vốn trong chat. Admin được quản trị schema và đọc audit. Chỉ mở cột đã phân loại.
3. Parse đúng một truy vấn GoogleSQL chỉ đọc. Kiểm tra toàn bộ cây SELECT/WITH, nguồn bảng, lineage cột qua alias/CTE, biểu thức lọc và join. Chặn nguồn ngoài, truy vấn động, wildcard chưa mở rộng an toàn, hàm ngoài danh sách và mọi trường hợp không xác định được quyền. Không tự sửa lỗi phân quyền.
4. Kiểm tra tên, loại cột và che PII còn sót trước khi tạo insight, chart, log hoặc trả kết quả. Ghi câu hỏi và SQL đã loại literal nhạy cảm. Không lưu JWT, kết quả thô hay thông tin cá nhân vào audit.

## Quyết định theo dry-run
MiB là mebibyte. 1 MiB bằng 1.048.576 byte. Xét tổng byte dự kiến của truy vấn, kể cả khi bảng kết quả chỉ có một dòng.

| Bytes dự kiến | Quyết định |
|---|---|
| 0 đến 52.428.799 | Sẵn sàng thực thi |
| 52.428.800 đến 209.715.200 | Bắt buộc người sở hữu duyệt đúng phiên bản SQL |
| Từ 209.715.201 | Chặn |
Mọi job thực thi đặt maximum_bytes_billed bằng trần cấu hình, mặc định 209.715.200. Dry-run lỗi hoặc thiếu thống kê thì dừng. SQL chỉnh sửa tạo phiên bản mới, chạy lại validator và dry-run, hủy quyền thực thi bản cũ. Hủy truy vấn đang chờ thì kết thúc lượt đó.

Audit ghi query_id, conversation_id, user_id, role, thời điểm UTC, câu hỏi/SQL đã làm sạch, phiên bản, bytes ước tính/thực tế, trạng thái, người duyệt, job_id và mã lỗi. Ghi cả lượt bị chặn. Chỉ giao một job cho mỗi phiên bản được duyệt. Kiểm tra lại chủ sở hữu, quyền, phiên bản và trạng thái tại server trong bước chuyển sang executing.

### Chỉ số giá vốn và lợi nhuận (BA Q-01)
Theo quyết định đang hiệu lực, chat của cả Analyst và Admin chặn truy cập giá vốn, kể cả qua phép tổng hợp. M12–M14 (giá vốn hàng bán, lợi nhuận gộp, biên lợi nhuận gộp) trả ACCESS_DENIED. Đề xuất mở các chỉ số tổng hợp chờ quyết định của PO và Tech Lead về vai trò, nguồn số liệu tổng hợp và mức chi tiết được phép. Việc chỉnh schema qua API Admin không cấp ngoại lệ cho chính sách này.
