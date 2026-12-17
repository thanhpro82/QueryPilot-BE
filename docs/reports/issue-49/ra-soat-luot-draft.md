# Issue #49 · Rà soát các câu còn ở trạng thái draft

Ngày 17/12/2026. Phạm vi là 35 câu có `review_status: draft` trong `eval/datasets/golden_vi.yaml`, gồm 36 lượt có SQL tham chiếu và 3 câu mơ hồ không có SQL.

**Kết luận: 35/36 lượt khớp `docs/business_glossary.md` v1.3. M03 cần bổ sung danh mục, H08 nên sửa cách viết.**

**Cập nhật ngày 17/12/2026:** BA [đồng ý cả hai điểm](https://github.com/thanhpro82/QueryPilot-BE/issues/49#issuecomment-7788605170). M03 và H08 đã sửa trong `golden_vi.yaml`, 35 câu chuyển sang `approved`. Phần dưới giữ nguyên nội dung lúc rà.

## Cách rà

1. Đối chiếu từng SQL với công thức chỉ số ở mục 2, chiều phân tích ở mục 3, ánh xạ giá trị ở mục 4 và kỳ thời gian ở mục 5 của glossary.
2. Chạy cả 36 SQL trên BigQuery. Tất cả chạy được, đều có dữ liệu và không có giá trị rỗng. Tổng dung lượng quét theo dry-run là 110 MiB.
3. Chạy thêm biến thể cho các câu nghi ngờ.

## Điểm cần xử lý

### M03 · "Sản phẩm đồ lót nào sắp hết hàng ở kho Chicago?"

SQL tham chiếu chỉ lấy `Intimates`. Glossary mục 4.3 ghi `Intimates` là "đồ lót, nội y" và `Underwear` là "quần lót, đồ lót nam", đồng thời quy định khi một từ khớp nhiều danh mục thì lấy tất cả.

| Danh mục | Số dòng |
| :--- | ---: |
| `Intimates`, đáp án hiện tại | 19 |
| `Underwear` | 1 |
| Cả hai | 20 |

Hai hướng xử lý:

1. **Đổi điều kiện thành `IN ('Intimates', 'Underwear')`.** Đề xuất chọn hướng này vì đúng quy tắc đã có.
2. Giữ SQL và đổi câu hỏi thành "đồ lót nữ".

Hướng 1 không làm đổi kết quả đã công bố. Chấm lại các SQL đã lưu, `full_fewshot` đúng lượt 1 thay cho lượt 3, vẫn là 1 trên 3 lần. `full` vẫn sai cả 3 lần. EX giữ nguyên 60,9% và 80,0%.

Nếu sửa thì cần cập nhật cả mục M03 trong `docs/evaluation_plan.md`.

### H08 · "Năm 2025 mỗi nhóm tuổi có bao nhiêu khách mua hàng?"

SQL dùng `ELSE '55 trở lên'`. Glossary mục 4.6 yêu cầu ghi rõ `WHEN u.age >= 55`. Bảng `users` không có tuổi rỗng nên hai cách cho cùng kết quả.

## Các lượt khớp

| Nhóm | Mã | Chỉ số đã đối chiếu |
| :--- | :--- | :--- |
| Dễ | E05 đến E15 | M01, M04, M26, M06, M15, M09, M22, M08, M23, M21, M28 |
| Trung bình | M08 đến M16 | M06, M24, M26, M15, M17, M01, M27, M23, M07 |
| Khó | H04 đến H10 | M29, M01, M06 và M11, M24, M10, M20 |
| Nối tiếp | F02 đến F05, mỗi hội thoại hai lượt | M04, M15, M01, M23 |

Các chỗ dễ sai đã kiểm tra:

- **M13 và M14** dùng đúng hai cột khác nhau: nguồn đăng ký ở `users.traffic_source`, nguồn của phiên ở `events.traffic_source`.
- **H06** nối kho qua `products.distribution_center_id`, đúng quy ước cho đơn bán.
- **H07 và H10** dùng `RANK()` theo D-10. H10 xếp hạng trên số chưa làm tròn.
- **H09** so ngưỡng 13% trên số chưa làm tròn. Danh mục liền dưới là 12,9% nên không có ca sát ngưỡng gây tranh cãi.

Ba câu mơ hồ A03, A04, A05 đúng kỳ vọng hỏi lại: A03 thiếu kỳ thời gian, A04 thiếu tiêu chí, A05 có thể là M23 hoặc M24.
