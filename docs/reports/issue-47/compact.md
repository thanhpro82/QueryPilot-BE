# #47 · Rút gọn prompt và đối chiếu kết quả

Ngày 16/12/2026 · Nền develop e3bdd56 · [Số liệu từng lượt](compact-ab.csv)

## Kết quả

| Chỉ số | Gốc | Cuối | Chênh lệch |
|---|---:|---:|---:|
| Input planner, 17 lần | 33.942 | 27.074 | −20,23% |
| Input sinh SQL, 15 lần | 145.170 | 111.004 | −23,54% |
| Tổng input | 179.112 | 138.078 | −41.034 (22,91%) |
| Trong đó được cache | 43.019 | 32.282 | −10.737 |
| Input chưa cache | 136.093 | 105.796 | −22,26% |
| Output | 5.223 | 6.192 | +18,55% |
| Input + output | 184.335 | 144.270 | −40.065 (21,73%) |
| EX theo lượt có gold | 12/14 | 13/14 | +1 lượt |
| Hỏi lại và chờ duyệt đúng trạng thái | 3/3 | 3/3 | Giữ nguyên |

Bản cuối giữ được tất cả lượt từng đúng, H01 từ sai thành đúng. Một phép đo mỗi phiên bản trên cùng nhóm dùng để điều chỉnh prompt chưa chứng minh cải thiện trên câu mới. Không quy phần trăm token thành tiền. Đầu ra tăng, đơn giá và tỷ lệ đọc cache có thể thay đổi.

## Đã thay đổi gì

Gộp các chỉ dẫn lặp về tồn kho, nguồn khách, mốc thời gian, cách làm rõ và bảng events. Giữ công thức dùng chung trong glossary. Gửi tên các trường metadata một lần trong column_fields, mỗi cột trở thành một dòng giá trị cùng thứ tự. Test tái dựng từng cột kiểm tra kiểu dữ liệu, mô tả, mẫu và điểm truy xuất. Không sửa chính sách SQL, chấm điểm hoặc gold.

- Bản first hỏi lại thừa ở M07, H02, H03 và trả thêm chiều lọc ở M02. Chỉ 12 lượt sinh SQL nên không dùng để kết luận tiết kiệm.
- Bản second khôi phục hướng dẫn về câu đủ rõ. H03 vẫn tự thêm tỷ lệ chuyển bước. Có 12 lượt phải gọi lại sau lỗi kết nối hoặc timeout. CSV chỉ ghi lượt đo hoàn tất, không phải hóa đơn cho toàn bộ thử nghiệm.
- Bản final phân biệt đếm phiên và tỷ lệ chuyển bước theo M28, nhắc hiển thị hạng và làm tròn theo QC-07. H01 trả đủ cột hạng, H03 trở về đúng 5 cột số phiên và nguồn.
- H02 vẫn lệch. Gold dùng ngày đầu tháng, chỉ xét năm 2025, tháng 1 không có tháng trước. Bản cuối dùng YYYYMM và lấy thêm 12/2024 để tính tăng trưởng tháng 1. Hai bên đều 12 dòng. Cần BA thống nhất cách hiểu trước khi chỉnh tiếp. Vẫn chấm sai.

## Cách đo và phạm vi

1. Chọn toàn bộ 16 ca review_status=seed của [golden_vi](../../../eval/datasets/golden_vi.yaml), gồm 17 lượt do F01 có hai lượt. F01.2 nhận câu hỏi trước làm lịch sử. M01 và F01.1 cùng câu, vì vậy các lượt không độc lập.
2. Chạy process_plan trên Azure:gpt-5.6-luna qua FPT. Cố định schema full, ngưỡng tồn 3 và ba ví dụ lấy từ 41 mẫu bằng Qwen theo câu gốc. Với F01.2 dùng câu độc lập về tháng 8/2025 để chọn ví dụ. Kiểm tra cùng ID và thứ tự ví dụ giữa các phiên bản. Không đánh giá biến động retrieval khi planner viết lại câu. Snapshot và audit riêng.
3. Cộng usage từ chat cho planner và SQL, không tính embedding, insight hay các phép thử phụ. Không có lượt sửa SQL trong so sánh chính. Mỗi bản chạy thành đợt riêng, không cố định seed sinh văn bản. Đo trên develop chưa tích hợp #70 và #71.
4. Giữ nguyên policy, dry-run và trần chạy tự động dưới 50 MiB. Đối chiếu kết quả SQL với gold bằng [results_match](../../../src/querypilot/evaluation/scoring.py), giữ order_sensitive. Tái dùng kết quả SQL giống nhau trong từng đợt chấm. Trong CSV, ready là trạng thái ngay trước thực thi, match là kết quả đối chiếu sau thực thi cho các lượt expected=completed.
5. A01, A02 chỉ kiểm tra trạng thái hỏi lại. M07 dry-run 152.587.462 byte, dừng chờ duyệt, không chạy thật. Thử riêng planner trên yêu cầu ghi, email, biên lợi nhuận và ngoài phạm vi. Bản gốc và cuối đều phân loại đúng 4/4.
6. Ruff sạch, 724 test đạt. Nên chạy lại trên tập độc lập sau khi tích hợp #70 để kiểm tra độ ổn định.
