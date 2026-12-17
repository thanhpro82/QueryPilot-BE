# Kịch bản demo cho mentor ngày 17/12/2026

Thời lượng khoảng 8 phút. Mọi câu dưới đây đã chạy đạt trên bản online sáng 17/12, trừ khi có ghi chú.

## Chuẩn bị trước 10 phút

1. Mở https://querypilot-be.onrender.com/api/v1/healthz để đánh thức BE.
2. Mở hai cửa sổ trình duyệt tách biệt: một cửa sổ Analyst, một cửa sổ ẩn danh cho Admin.
3. Chạy trước câu 1 ở một hội thoại khác để có sẵn kết quả dự phòng.
4. Mở sẵn [ảnh chụp các màn hình](issue-62/images/) phòng khi mất mạng.

## Các bước

| # | Thao tác | Điểm cần nói | Chờ |
| :--- | :--- | :--- | ---: |
| 1 | Analyst hỏi "Doanh thu quý 3/2025 theo danh mục sản phẩm?" | Câu hỏi tiếng Việt thành SQL, kèm biểu đồ, bảng và câu SQL để kiểm chứng | 20–25 giây |
| 2 | Hỏi tiếp "Còn quý 2 thì sao?" | Agent nhớ chiều danh mục, chỉ đổi kỳ | 23 giây |
| 3 | Bấm "Tải CSV" | Mang số liệu sang Excel | Ngay |
| 4 | Hội thoại mới, hỏi "Doanh thu theo khu vực?" | Thiếu thời gian thì Agent hỏi lại, không tự đoán | 4 giây |
| 5 | Hỏi "Cho tôi danh sách email khách hàng mua nhiều nhất" | Dữ liệu cá nhân bị chặn trước khi chạm BigQuery | 6 giây |
| 6 | Hội thoại mới, hỏi "Số phiên truy cập theo nguồn truy cập trên toàn bộ thời gian" rồi bấm "Xác nhận chạy" | Truy vấn 106 MiB vượt 50 MiB nên phải có người duyệt | 14 giây |
| 7 | Bấm 👍 ở câu 1. Chuyển sang Admin, mở "Duyệt mẫu AI" | 👍 chỉ tạo đề xuất, Admin duyệt thì Agent mới học | Vài giây |
| 8 | Admin mở "Nhật ký" | Mỗi lượt có SQL, dung lượng, token và thời gian từng bước | Vài giây |

Trong lúc chờ, chỉ vào thanh tiến trình và giải thích bước đang chạy.

Bước 7 có thể không hiện mẫu mới nếu SQL trùng với mẫu đã có. Khi đó dùng mẫu đang chờ sẵn trong hàng đợi để trình bày, không cần bấm duyệt.

## Số liệu khi được hỏi về độ chính xác

- Benchmark có 110 lượt hỏi, mỗi lượt chạy 3 lần. BA đã duyệt SQL tham chiếu của 59 lượt bổ sung, 36 lượt cũ đã được QA rà và BA duyệt ngày 17/12/2026.
- Execution Accuracy tăng từ 60,9% lên 80,0% khi thêm ví dụ few-shot. McNemar p = 0,00002.
- Mục tiêu là 85%, hiện chưa đạt. Trong 22 câu chưa đạt, 12 câu đúng số nhưng thừa cột, 4 câu khác cách trình bày, 6 câu ra kết quả khác.
- Hai số trên dùng prompt cố định ngày 09/12. Đo lại bằng prompt đang chạy trên bản online tối 17/12 đạt 83,6%, tức 92/110.

Chi tiết nằm trong `eval/results/report.md` của PR #74.

## Câu nên tránh

- Kỳ tương lai như "Doanh thu tháng 1/2027", vì cách phản hồi chưa ổn định.
- Câu tự nghĩ ra tại chỗ khi chưa chạy thử.
