# BE #60 · Duyệt ví dụ từ phản hồi

[Quyết định của PM](https://github.com/thanhpro82/QueryPilot-BE/issues/60#issuecomment-7685468937) · [Hợp đồng FE #16](../../api_spec.md) · [Dữ liệu](../../data_model.md)

Một lượt thích là đề xuất. Admin xem câu gốc, câu độc lập mà Agent hiểu, người gửi, SQL và tối đa ba dòng đã lọc trước khi quyết định. Chỉ câu độc lập và SQL đã duyệt được dùng làm ví dụ. Không đưa email, bảng kết quả hay vector vào prompt ví dụ.

## Điều kiện tạo mẫu

- Phản hồi của chủ lượt completed được lưu trước. HTTP 204 xác nhận đã lưu đánh giá. Việc xét mẫu chạy nền trong tiến trình. Nếu tiến trình dừng giữa chừng hoặc kho mẫu lỗi, lượt thích vẫn còn và người dùng có thể gửi lại.
- Chỉ xét 👍 có câu độc lập, có dòng kết quả, cả ước tính và số byte xử lý đã biết và dưới 50 MiB. Kiểm lại SQL theo quyền hiện tại, bỏ qua văn bản có dấu hiệu liên hệ theo bộ lọc quản trị.
- Chuẩn hóa SQL bằng sqlglot, bỏ comment và giữ literal. Hai câu khác năm hoặc giới tính không gộp. SQL trùng kể cả mẫu bị từ chối hoặc tắt không tạo mẫu mới. Ràng buộc duy nhất xử lý hai lượt ghi đồng thời.
- Tái dùng vector câu hỏi trong cache. Khi thiếu, thử gọi Qwen một lần. Cosine chỉ gợi ý mẫu đã duyệt gần nhất. Lỗi gợi ý vẫn cho tạo bản nháp không vector. Đổi sang 👎 chỉ đánh dấu mẫu đang chờ. Phản hồi cũ thiếu câu độc lập không tạo mẫu.

## Quyết định của Admin

Admin có thể từ chối hoặc duyệt mẫu chờ. Duyệt và bật lại đều kiểm tra SQL và tạo embedding 1536 chiều trước khi ghi nguyên tử. Nếu lỗi thì trạng thái cũ được giữ. Nếu một quyết định khác hoặc cờ rút lượt thích thay đổi trong lúc xử lý, trả 409 và FE tải lại. Chỉ mẫu approved có vector được truy xuất. Tắt mẫu loại khỏi lượt truy xuất kế tiếp, kể cả sau khi nạp lại seed. Analyst nhận 403. Không tự sửa SQL và không học từ câu chưa giải quyết trong #60.
