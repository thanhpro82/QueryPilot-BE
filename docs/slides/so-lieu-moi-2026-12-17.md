# Số liệu mới nhất cho slide, đo đến tối 17/12/2026

Slide 8 đến 13 đã cập nhật trong `QueryPilot_Slides.html`, trong đó có 3 slide mới, nên các slide phía sau lùi 3 số so với trước. Slide 15 đến 19 và 21, 22 chưa sửa, bảng dưới ghi số hiện có và số thay thế.

## Nguồn số

- **Token và chi phí:** nhật ký Admin của bản online, 86 lượt hỏi chạy trọn từ câu hỏi đến nhận định, từ 16/12 đến tối 17/12. Phần lớn là lượt kiểm thử, chưa phải người dùng thật. Số cũ đo trên 17 câu mẫu.
- **Độ chính xác:** benchmark 110 lượt hỏi, 3 lần mỗi lượt, dùng prompt đang chạy online. Dữ liệu ở `eval/results/product-110` trong PR #81.
- **Đơn giá:** giữ như slide 15. Tỷ giá tạm 1 USD ≈ 26.000 đ.

## Slide 16: chi phí từng bước

| Bước | Token vào giá thường | Token vào từ cache | Token ra | Chi phí |
| :--- | ---: | ---: | ---: | ---: |
| Hiểu câu hỏi và viết SQL, chưa có cache | 9.080 | 0 | 368 | $0,00226 (59 đ) |
| Hiểu câu hỏi và viết SQL, đã có cache | 963 | 8.117 | 368 | $0,00080 (21 đ) |
| Tóm tắt kết quả, gồm cả kết quả nhiều dòng | 700 | 0 | 188 | $0,00037 (9 đ) |
| Tìm ví dụ mẫu | 46 | 0 | 0 | $0,0000032 (0,08 đ) |

Tách riêng hai lần gọi AI ở bước đầu:

| Lần gọi | Tổng token vào | Trong đó từ cache | Token ra |
| :--- | ---: | ---: | ---: |
| Hiểu câu hỏi | 1.649 | 1.491 | 108 |
| Viết SQL | 7.431 | 6.626 | 260 |

- Slide đang ghi "phần viết SQL chưa đo cache" và "chưa đo tóm tắt nhiều dòng". Hai phần này nay đã có số.
- Dòng "đã có cache" là trung bình đo thật của 86 lượt. Dòng "chưa có cache" tính từ cùng số token, coi toàn bộ là giá thường.

## Slide 17: chi phí một câu hỏi

| Tình huống | Chưa có cache | Đã có cache | Đang ghi trên slide |
| :--- | ---: | ---: | :--- |
| Viết SQL rồi dừng chờ duyệt | $0,00226 (59 đ) | $0,00080 (21 đ) | 59 đ và 52 đ |
| Chạy trọn, có tóm tắt | $0,00263 (68 đ) | $0,00116 (30 đ) | 63 đ và 56 đ |
| 1.000 câu chạy trọn | $2,63 (68 nghìn đ) | $1,16 (30 nghìn đ) | 63 nghìn và 56 nghìn đ |

- Một câu hỏi dùng trung bình khoảng 9.800 token vào và 555 token ra, tính cả bốn bước.
- 86 lượt thật nằm trong khoảng 15 đến 76 đ mỗi câu.
- Các lượt kiểm thử chạy gần nhau nên hầu hết có cache. Khi ít người dùng, chi phí sẽ gần mức 68 đ hơn. Nên trình bày khoảng 30 đến 68 đ, không chỉ nêu 30 đ.

## Slide 18 và 19

| Chỗ cần sửa | Đang ghi | Số mới |
| :--- | :--- | :--- |
| Slide 18, AI cho mỗi câu hỏi | $0,0022 – $0,0024 (56 – 63 đ) | $0,0012 – $0,0026 (30 – 68 đ) |
| Slide 18, AI cho 1.000 câu hỏi | $2,15 – $2,43 (56 – 63 nghìn đ) | $1,16 – $2,63 (30 – 68 nghìn đ) |
| Slide 19, AI tự làm | 56 – 63 đ mỗi câu | 30 – 68 đ mỗi câu |
| Slide 19, thời gian chờ | đo 1 câu thật: 29 giây | trung vị 19,4 giây, 95% số lượt dưới 34 giây, đo 86 lượt |
| Slide 19, độ chính xác | 80,0% trên 110 câu, prompt cố định | 83,6% (92/110), prompt đang chạy online, mục tiêu 85% |
| Slide 19, điểm hòa vốn | khoảng 60 đ | tối đa khoảng 70 đ |

Các chú thích "kết quả 1 dòng", "chưa gồm tóm tắt nhiều dòng" và "chưa phải prompt của bản đang triển khai" ở slide 17, 18, 19 và phần ghi chú cũng cần sửa theo.

Bước tự sửa SQL vẫn chưa đủ số để lấy trung bình. Nhật ký chỉ có 2 lượt, cả hai sửa 2 lần rồi bị chặn, tốn 171 đ và 249 đ.

## Slide 21 và 22

Hai slide còn ghi "Đang ở đây · 10/12", "trước mốc mở dùng thử 14/12" và "28 câu hỏi mẫu". Bản online đã chạy, kho mẫu đã duyệt có 41 câu.

## Số đánh giá dùng chung

| Chỉ số | Giá trị |
| :--- | :--- |
| EX, prompt đang chạy online | 92/110 = 83,6%, khoảng tin cậy 95% từ 75,6 đến 89,4% |
| Theo độ khó | dễ 33/33, trung bình 26/33, khó 12/22, nối tiếp 21/22 |
| Ba lần hỏi ra cùng một bảng kết quả | 96/106 = 90,6% |
| Hỏi lại đúng câu mơ hồ | 10/11 |
| Hỏi lại thừa câu đã rõ | 12/99 |
| Faithfulness của lời nhận định | 0,986 trên 107 câu trả lời |
| So sánh không ví dụ và 3 ví dụ, prompt cố định | 60,9% và 80,0%, p < 0,001 |

Chênh lệch giữa 80,0% và 83,6% chưa có ý nghĩa thống kê, p = 0,54. Không nên nói prompt mới tốt hơn.
