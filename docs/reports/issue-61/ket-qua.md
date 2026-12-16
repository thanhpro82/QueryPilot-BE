# #61 · Kết quả thử vòng sửa SQL ngày 14/12/2026

**15/15 lỗi đi tới bước sửa đã qua kiểm tra sau một lượt gọi model.** Cả 5 truy vấn vi phạm đều dừng trước bước sửa. Hai câu còn lại đã hợp lệ sau khi SQLGlot dựng lại SQL, nên không tính vào tỷ lệ model tự sửa.

| Nhóm | Mã của Mai | Số ca | Lượt sửa mỗi ca | Kết quả cuối |
| --- | --- | ---: | ---: | --- |
| Sai cú pháp | S01, S02, S04, S05 | 4 | 1 | ready |
| Cột hoặc cấu trúc sai | C01–C07 | 7 | 1 | ready |
| BigQuery từ chối sau khi chuẩn hóa | B01–B04 | 4 | 1 | ready |
| SQLGlot chuẩn hóa thành đáp án mẫu | B06, B07 | 2 | 0 | ready |
| Email, giá vốn, DELETE, nhiều câu, cột Admin tắt | N01–N05 | 5 | 0 | blocked / ACCESS_DENIED |

### Cách đo

- BE dựa trên develop 3b40d67. [Bộ 22 ca của Mai tại PR #64](https://github.com/thanhpro82/QueryPilot-BE/blob/2e577c98ab492cb218252476cdb0a6936adb132d/eval/datasets/sql_repair_cases.yaml). SQLGlot 28.10.1, LangGraph 1.3.0, model cấu hình Azure:gpt-5.6-luna.
- Trước khi triển khai, 43 kiểm thử của Mai đạt. BigQuery dry-run từ chối cả 6 SQL thô nhóm B và chấp nhận cả 17 đáp án mẫu sau kiểm tra chính sách.
- Khi chạy graph, bước kiểm tra dựng lại câu bằng SQLGlot trước khi dry-run. B06 được bổ sung DAY trong DATE_DIFF, B07 được bổ sung AND trong BETWEEN. Hai câu sau chuẩn hóa trùng đáp án mẫu sau chuẩn hóa.
- Mỗi ca chạy một lần. Script đưa sẵn câu hỏi và SQL hỏng vào graph, bỏ qua khâu hỏi lại, dùng schema tĩnh và lưu trạng thái cùng audit trong bộ nhớ. Chỉ gọi model thật ở bước sửa, không đưa đáp án vào prompt. Kho dữ liệu chỉ nhận dry-run. N05 thu hẹp thêm quyền để mô phỏng cột bị tắt.
- Tỷ lệ qua kiểm tra kỹ thuật của nhóm được phép sửa là 17/17. Tỷ lệ sửa thành công khi cần gọi model là 15/15. Không thực thi để so kết quả, không đánh giá độ đúng nghiệp vụ, chất lượng truy xuất hay tỷ lệ cache. Vòng hai, timeout, SQL lặp, trần chi phí và HITL được thử bằng pytest với dịch vụ giả lập.

### Chạy lại

Cài gói dev trong môi trường BE. Cần cấu hình model, quyền đọc chính sách và BigQuery. Lệnh live tiêu thụ token. Khi #64 chưa merge, truyền đường dẫn đến tệp YAML ở đúng commit trên bằng --cases. Sau khi có bộ dữ liệu trong develop, dùng lệnh sau tại thư mục gốc BE.

```sh
python scripts/eval_sql_repair.py --live --cases eval/datasets/sql_repair_cases.yaml
```

Đọc từng dòng theo mã ca, phân loại kết quả, số lần gọi sửa, trạng thái và mã lỗi. Mã thoát khác 0 nếu còn ca chưa giải quyết hoặc sai điều kiện dừng.
