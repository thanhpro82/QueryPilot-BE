# QueryPilot · Sơ đồ chi tiết P1

BE e3bdd56 · FE 0699435 · 15/12/2026. [Bản chiếu](index.html) · [Đối chứng](do-luong.md)

## 1. Hai lần duyệt, hai quyết định khác nhau

Hai quyết định này diễn ra ở hai thời điểm. Mỗi lượt hỏi có thể dừng sớm khi không đủ quyền, chưa rõ ý hoặc vượt trần chi phí.

```mermaid
flowchart LR
  N0(["Người dùng hỏi<br/>Hội thoại nhiều lượt"])
  N1["LangGraph + LLM<br/>Hiểu ý → RAG → SQL"]
  N2["Kiểm tra SQL<br/>Quyền · sửa lỗi · chi phí"]
  N3["Duyệt chạy<br/>Nếu đạt ngưỡng"]
  N4(["pgvector<br/>Dùng cho câu hỏi sau"])
  N5["Admin duyệt mẫu<br/>Kiểm tra câu và SQL"]
  N6["Người dùng thích<br/>Lọc trùng và xét điều kiện"]
  N7["BigQuery đọc<br/>Trả kết quả cho người hỏi"]
  N0 --> N1
  N1 --> N2
  N2 --> N3
  N3 -->|Được phép chạy| N7
  N7 --> N6
  N6 --> N5
  N5 --> N4

```

**Người hỏi quyết định chi phí** — Duyệt chạy chỉ cho phép thực thi đúng phiên bản truy vấn hiện tại. Câu hỏi mới hay cũ đều theo cùng chính sách. Gửi phản hồi là tùy chọn sau khi có kết quả.

**Admin quyết định ví dụ dùng lại** — Feedback Loop là vòng phản hồi từ kết quả đã chạy đến ví dụ cho lượt sau. Các mẫu được duyệt cung cấp ngữ cảnh khi hỏi, không huấn luyện lại trọng số model.

[query_plan.py](https://github.com/thanhpro82/QueryPilot-BE/blob/e3bdd56/src/querypilot/query_plan.py) · [few_shot.py](https://github.com/thanhpro82/QueryPilot-BE/blob/e3bdd56/src/querypilot/few_shot.py)

## 2. Từ câu hỏi đến câu SQL đầu tiên

Ví dụ trong cùng cuộc trò chuyện, người dùng hỏi “Doanh thu quý III/2025?” rồi hỏi tiếp “Còn theo danh mục?”

```mermaid
flowchart LR
  N0(["Bạn đặt câu hỏi<br/>POST /query/plan"])
  N1["FastAPI xác thực<br/>JWT · vai trò · chủ phiên"]
  N2["LLM hiểu câu hỏi<br/>Tối đa 8 lượt gần nhất"]
  N3{"Đủ ý?<br/>Đúng phạm vi?"}
  N4(["Trả bản xem trước<br/>GET hoặc SSE"])
  N5["Kiểm tra SQL<br/>Quyền và chi phí"]
  N6["LLM sinh SQL<br/>Schema + glossary"]
  N7["Truy xuất RAG<br/>0–3 ví dụ đã duyệt"]
  N0 --> N1
  N1 --> N2
  N2 --> N3
  N3 -->|Đủ ý| N7
  N7 --> N6
  N6 --> N5
  N5 --> N4
  N3 --> X(["Thiếu ý → hỏi lại"])

```

**Giữ ngữ cảnh** — Một conversation_id chứa nhiều query_id. Câu hỏi nối tiếp được viết lại thành “Doanh thu quý III/2025 theo danh mục?”. Hệ thống cho hỏi rõ tối đa hai lượt liên tiếp.

**Giới hạn của Agent** — LangGraph điều phối các bước trong backend. Nếu thiếu quyền hoặc câu hỏi ngoài phạm vi, luồng dừng. FE chỉ nhận trạng thái và kết quả được phép hiển thị.

[query_plan.py](https://github.com/thanhpro82/QueryPilot-BE/blob/e3bdd56/src/querypilot/query_plan.py#L544) · [main.py](https://github.com/thanhpro82/QueryPilot-BE/blob/e3bdd56/src/querypilot/main.py#L147)

## 3. Không có mẫu giống thì Agent làm gì?

Ví dụ mẫu giúp model chọn cách viết SQL. Câu hỏi mới vẫn được xử lý ngay cả khi không có ví dụ nào đạt ngưỡng.

```mermaid
flowchart LR
  N0(["Câu đã làm rõ<br/>Một câu độc lập"])
  N1["Vector câu hỏi<br/>Đọc cache hoặc gọi Qwen"]
  N2["pgvector<br/>Lấy tối đa 10 ứng viên"]
  N3{"Có mẫu?<br/>Cosine ≥ 0,50"}
  N4(["SQL đề xuất<br/>Phải qua kiểm tra"])
  N5["LLM sinh SQL<br/>Câu hỏi + ngữ cảnh"]
  N6["Thêm 1–3 ví dụ<br/>MMR ưu tiên đa dạng"]
  N7["Không có ví dụ<br/>Vẫn có schema"]
  N0 --> N1
  N1 --> N2
  N2 --> N3
  N3 -->|Có| N6
  N3 -->|Không| N7
  N6 --> N5
  N7 -->|Chỉ dùng ngữ cảnh nền| N5
  N5 --> N4

```

**Prompt gồm những gì?** — System chứa hướng dẫn GoogleSQL, định nghĩa nghiệp vụ, schema được phép, ngày tham chiếu, ngưỡng tồn kho và các ví dụ nếu có. User chứa câu hỏi đã làm rõ.

**Hiện tại không tự gửi duyệt** — Thiếu mẫu không tạo bản nháp. Nếu chưa trả được kết quả, P1 chưa lưu câu đó thành ví dụ. Đề xuất gửi mọi câu mới cho Admin là phạm vi mở rộng.

[rag_retriever.py](https://github.com/thanhpro82/QueryPilot-BE/blob/e3bdd56/src/querypilot/rag_retriever.py#L607) · [query_plan.py](https://github.com/thanhpro82/QueryPilot-BE/blob/e3bdd56/src/querypilot/query_plan.py#L139)

## 4. LangGraph sửa lỗi cột sai như thế nào?

Ví dụ LLM viết oi.price trong khi tên đúng là oi.sale_price. Backend kiểm tra cả câu để tránh bỏ sót cột cấm nằm sau cột viết sai.

```mermaid
flowchart LR
  N0(["SQL do LLM tạo<br/>Bản đầu tiên"])
  N1["Kiểm tra lại<br/>sql_policy → dry-run"]
  N2{"Lỗi gì?<br/>Phân loại tại BE"}
  N3(["Qua kiểm tra<br/>Xét ngưỡng duyệt"])
  N4(["Dừng sửa<br/>Trả lỗi tiếng Việt"])
  N5["LLM sửa SQL<br/>SQL cũ + gợi ý đã lọc"]
  N6{"Còn lượt?<br/>Tối đa 2 lần"}
  N7(["Chặn ngay<br/>Quyền hoặc chi phí"])
  N0 --> N1
  N1 --> N2
  N2 -->|Đạt| N3
  N2 -->|Kỹ thuật| N6
  N2 -->|Vi phạm| N7
  N6 -->|Có| N5
  N6 -->|Hết lượt| N4
  N5 -->|SQL mới| N1
  N5 -->|Lặp| N4

```

**Được sửa** — Sai cú pháp, sai cột hoặc cấu trúc kỹ thuật, lỗi SQL 400 đã nhận diện. Gợi ý tối đa 300 ký tự. Mỗi bản mới phải qua lại chính sách và BigQuery dry-run.

**Không được sửa** — Lệnh ghi, dữ liệu nhạy cảm, nguồn bị khóa, chi tiết phiên bị cấm hoặc vượt trần đều dừng. Lỗi dịch vụ cũng dừng. Ngân sách chung 120 giây, không tự sửa SQL Admin nhập.

[sql_repair.py](https://github.com/thanhpro82/QueryPilot-BE/blob/e3bdd56/src/querypilot/sql_repair.py) · [query_plan.py](https://github.com/thanhpro82/QueryPilot-BE/blob/e3bdd56/src/querypilot/query_plan.py#L633)

## 5. Ai quyết định có chạy BigQuery?

Dry-run kiểm tra SQL và ước tính số byte phải quét. Đây là cổng duyệt chi phí cho một phiên bản truy vấn, tách biệt với duyệt mẫu học.

```mermaid
flowchart LR
  N0(["SQL hợp lệ<br/>Ước tính dung lượng"])
  N1{"Quét bao nhiêu?<br/>Ngưỡng đang dùng"}
  N2["Chờ người hỏi<br/>50–200 MiB"]
  N3{"Duyệt?<br/>Trong 15 phút"}
  N4(["Hiển thị kết quả<br/>Bảng · biểu đồ · tóm tắt"])
  N5["BigQuery đọc<br/>Đúng job và phiên bản"]
  N6["Kiểm tra khi chạy<br/>Quyền + dự toán mới"]
  N7(["Hủy hoặc hết hạn<br/>Không thực thi"])
  N0 --> N1
  N1 -->|Cần duyệt| N2
  N2 --> N3
  N3 -->|Đồng ý| N6
  N3 -->|Hủy| N7
  N1 -->|Dưới 50 MiB| N6
  N6 --> N5
  N5 --> N4
  N1 --> X(["Trên 200 MiB → chặn"])

```

**Chốt trước khi chạy** — Dưới 50 MiB, FE tự gửi execute. Từ 50 đến hết 200 MiB, người hỏi xác nhận. Chỉ Admin được sửa tay, sửa xong phải xem dự toán mới. Ngưỡng có thể thay đổi.

**Chốt sau khi chạy** — Khi có dòng dữ liệu, model có thể viết diễn giải. Nếu bước này lỗi, backend dùng tóm tắt dự phòng. Khi mất kết nối, backend tra lại job cũ để tránh chạy trùng.

[warehouse.py](https://github.com/thanhpro82/QueryPilot-BE/blob/e3bdd56/src/querypilot/warehouse.py#L185) · [query_plan.py](https://github.com/thanhpro82/QueryPilot-BE/blob/e3bdd56/src/querypilot/query_plan.py#L254)

## 6. Một lượt thích chưa biến SQL thành mẫu

Chỉ chủ truy vấn đã hoàn tất mới đánh giá được. API trả 204 khi đã lưu phản hồi. Backend xét điều kiện tạo mẫu ở bước nền.

```mermaid
flowchart LR
  N0(["Đã có kết quả<br/>completed"])
  N1{"Đánh giá?<br/>Lưu theo query_id"}
  N2{"Đủ điều kiện?<br/>Dưới 50 MiB"}
  N3{"SQL trùng?<br/>Giữ giá trị lọc"}
  N4(["Ghi nhận góp ý<br/>Không hạ hạng mẫu"])
  N5["Có nháp đang chờ?<br/>Nếu có, gắn cờ rút thích"]
  N6(["Chỉ lưu phản hồi<br/>Không thêm mẫu"])
  N7["Chờ Admin duyệt<br/>pending · chưa có vector"]
  N0 --> N1
  N1 -->|Thích| N2
  N1 -->|Không thích| N5
  N5 --> N4
  N2 -->|Đủ| N3
  N2 -->|Thiếu| N6
  N3 -->|Trùng| N6
  N3 -->|Mới| N7

```

**Điều kiện cho lượt thích** — Phải có dòng dữ liệu, câu độc lập, SQL còn được phép và qua lọc thông tin riêng tư. Cả byte ước tính và đã xử lý phải dưới 50 MiB. Chuẩn hóa SQL vẫn giữ 2025 khác 2024.

**Nếu đổi ý hoặc bấm nhiều lần** — Đổi từ thích sang không thích chỉ gắn cờ cho bản chờ. Đổi lại sẽ bỏ cờ. Mẫu đã duyệt vẫn giữ nguyên. Hash SQL và mã lượt gốc chặn bản sao, kể cả khi gửi đồng thời.

[few_shot.py](https://github.com/thanhpro82/QueryPilot-BE/blob/e3bdd56/src/querypilot/few_shot.py#L90) · [query_plan.py](https://github.com/thanhpro82/QueryPilot-BE/blob/e3bdd56/src/querypilot/query_plan.py#L997)

## 7. Admin bật và tắt mẫu trong pgvector

Admin xem câu gốc, câu Agent hiểu, người gửi, SQL, tối đa ba dòng đã lọc và mẫu gần giống. Màn hình Admin thuộc FE PR #23.

```mermaid
flowchart LR
  N0["Bản nháp<br/>pending"]
  N1["Kiểm tra SQL<br/>Qwen · 1.536 chiều"]
  N2["Đang dùng<br/>approved · verified"]
  N3(["Truy xuất lần sau<br/>Ứng viên cho RAG"])
  N4(["Từ chối<br/>rejected"])
  N5(["Giữ trạng thái cũ<br/>Không lưu thay đổi"])
  N6["Đã tắt<br/>disabled"]
  N7(["Không truy xuất<br/>Giữ bản ghi"])
  N0 -->|Duyệt| N1
  N0 -->|Từ chối| N4
  N1 -->|Đạt| N2
  N1 -->|Lỗi| N5
  N2 --> N3
  N2 -->|Tắt| N6
  N6 -->|Bật lại| N1
  N6 --> N7

```

**Không tự học từ mọi câu** — Lượt thích dùng lại vector câu hỏi hoặc thử gọi Qwen một lần. Nếu lỗi vẫn tạo nháp. Chỉ khi duyệt thành công mới lưu vector chính thức.

**Kho có tăng mãi không?** — Có lọc trùng, từ chối, tắt và bật lại. Nạp lại seed không tự bật mẫu đã tắt. P1 chưa có API xóa hẳn, thời hạn tự xóa hay trần số mẫu.

[few_shot.py](https://github.com/thanhpro82/QueryPilot-BE/blob/e3bdd56/src/querypilot/few_shot.py#L290) · [009_feedback_review.sql](https://github.com/thanhpro82/QueryPilot-BE/blob/e3bdd56/migrations/009_feedback_review.sql)
