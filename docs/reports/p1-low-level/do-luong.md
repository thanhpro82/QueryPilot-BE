# QueryPilot P1 · Ghi chú trình bày và kiểm chứng ngày 15/12/2026

[Bản chiếu 9 trang](index.html) · [7 sơ đồ Mermaid](so-do.md) · [Số liệu từng yêu cầu](usage.json)

> **Cập nhật từ [PR #70](https://github.com/thanhpro82/QueryPilot-BE/pull/70).** Các phép thử A–E bên dưới mô tả giai đoạn khảo sát trên e3bdd56. [Báo cáo sau triển khai](../issue-47/ket-qua.md) dùng bộ mã A–C riêng. Bản mới giảm 44.916 token chưa cache trên 6 câu, tổng input tăng 4 token. Kết quả khớp gold 6/6. Luồng duyệt mẫu đã được kiểm tra bằng FE #23 với pgvector riêng.

Đối chiếu [BE e3bdd56](https://github.com/thanhpro82/QueryPilot-BE/tree/e3bdd56), [FE 0699435](https://github.com/thanhpro82/QueryPilot-FE/tree/0699435) và [FE PR #23 còn mở](https://github.com/thanhpro82/QueryPilot-FE/pull/23). Chưa nghiệm thu màn hình duyệt mẫu trên bản online.

## Gợi ý trình bày trong một phút

> Em lấy ví dụ người dùng hỏi “Doanh thu quý III theo danh mục?”. Nếu chưa rõ năm, Agent hỏi lại. Khi đã rõ, backend tìm trong kho ví dụ đã duyệt. Kể cả không có ví dụ phù hợp, model vẫn có schema và định nghĩa nghiệp vụ để đề xuất SQL.
>
> Nếu model viết nhầm tên cột, LangGraph có thể cho sửa tối đa hai lần. Nếu đụng cột bị cấm thì dừng ngay. BigQuery ước tính trước lượng dữ liệu phải đọc. Khi cần duyệt, người hỏi quyết định có chạy phiên bản SQL đó không.
>
> Sau khi có kết quả, lượt thích chỉ tạo cơ hội đề xuất mẫu. Admin kiểm tra rồi mới cho dùng lại. Lượt không thích giúp ghi nhận vấn đề, không tự tắt mẫu đã duyệt. Điểm em cần đo là các câu hỏi sau có trả đúng số liệu hơn không.

## Đọc sơ đồ theo từng chốt

1. **Phiên và lượt.** FE gửi câu hỏi và conversation_id nếu có tới POST /api/v1/query/plan. FastAPI xác thực JWT qua Supabase, kiểm tra quyền và hội thoại của người dùng. Backend trả 202 với query_id mới. GET hoặc SSE đọc snapshot, dùng revision để phân biệt lần cập nhật. Bản ghi hội thoại trong query_previews khác bản ghi ví dụ trong few_shot_examples.
2. **Hiểu câu hỏi.** Planner nhận tối đa 8 lượt gần nhất, gồm câu hỏi, lời hỏi lại và phần insight rút gọn nếu có. Nó có thể từ chối, hỏi rõ, tóm tắt khi hết lượt hoặc trả câu độc lập. Số lần hỏi rõ và số lần sửa SQL là hai bộ đếm riêng.
3. **Tìm ví dụ.** Ở cấu hình full, backend nạp schema được phép. Qwen biểu diễn câu hỏi độc lập thành 1.536 số. RPC tìm tối đa 10 mẫu đang bật có vector. Với ngưỡng đang đo 0,50, MMR chọn tối đa 3 ví dụ vừa liên quan vừa tránh lặp ý. Nếu không có ứng viên đạt ngưỡng, model vẫn sinh SQL. Backend kiểm tra quyền lần nữa sau sinh. Không có nhánh tự đưa câu lạ hay câu trả lời sai vào hàng chờ.
4. **Sửa SQL.** Model nhận câu đã làm rõ, ngữ cảnh, SQL lỗi và gợi ý kỹ thuật tối đa 300 ký tự. Quy tắc backend quyết định được sửa hay phải dừng. Không đưa nguyên văn lỗi BigQuery cho người dùng. SQL lặp sau tách token sẽ dừng. Bản sửa quay lại kiểm tra cả chính sách lẫn dry-run. Trong [22 ca của Mai](../issue-61/ket-qua.md), 15 ca được model sửa sau một lượt, 2 ca SQLGlot tự chuẩn hóa và 5 ca chặn ngay. Đây là kiểm tra kỹ thuật.
5. **Chạy dữ liệu.** Ngưỡng đọc được khi đo là 52.428.800 và 209.715.200 byte. 1 MiB = 1.048.576 byte. Khi dưới ngưỡng đầu FE gửi approved=false, từ ngưỡng đầu tới hết trần phải xác nhận approved=true, trên trần bị chặn. Chủ lượt xác nhận đúng version, chỉ Admin sửa tay. Backend kiểm tra lại khi execute, có thể yêu cầu duyệt lại. Truy vấn thật dùng job_id ổn định, audit và cơ chế khôi phục. Đầu ra gồm bảng, biểu đồ nếu phù hợp và diễn giải. LLM có thể nhận dữ liệu kết quả để tóm tắt.
6. **Phản hồi.** POST /api/v1/feedback nhận query_id và rating up hoặc down. Phản hồi hiện tại lưu trong snapshot. HTTP 204 xác nhận đã lưu đánh giá, không cam kết đã có nháp. Đề xuất chạy nền, có thể mất nếu tiến trình dừng. Không có cơ chế tự học từ câu bị lỗi chưa có kết quả.
7. **Duyệt mẫu.** Với lượt thích đạt điều kiện, backend dùng SHA-256 trên SQL chuẩn hóa, giữ literal. Đổi 2025 thành 2024 tạo khóa khác. Cách viết SQL khác nhau vẫn có thể tạo hai mẫu tương đương về nghiệp vụ. Cosine cao chỉ là tín hiệu tham khảo. Admin xem câu gốc, câu độc lập, người gửi, SQL và tối đa 3 dòng được lọc. Phiên bản cũ thiếu câu độc lập không tạo mẫu. Khi đổi từ thích sang không thích, cờ feedback_withdrawn chỉ áp dụng cho bản chờ. Cờ này không tự từ chối.

### Ba thứ dễ nhầm

| Cơ chế | Tái dùng gì | Khi không tìm thấy |
|---|---|---|
| Prompt caching tại gateway | Phần prompt đầu vào trùng nhau | Model xử lý thêm token đầu vào. Không có bước gửi Admin. |
| Cache embedding | Vector của cùng model và chuỗi câu hỏi | Gọi Qwen nếu có cấu hình. Khi xét lượt thích, lỗi gợi ý vẫn cho tạo nháp. |
| RAG bằng pgvector | Câu hỏi và SQL tương tự đã được duyệt | Dùng schema và glossary. Vẫn sinh SQL mới và kiểm tra lại. |

## Phép đo 1 · Prompt caching có tiết kiệm không?

[PR #54](https://github.com/thanhpro82/QueryPilot-BE/pull/54) ghi nhận tỷ lệ cache 17% → 93% trên phép đo trước. Mức tăng là 76 điểm phần trăm. Đây không phải số token đầu vào biến mất hay phần trăm tiền tiết kiệm.

Thử lại ngày 15/12 với Azure:gpt-5.6-luna trên gateway FPT, sáu câu seed E01, E02, E03, E04, M01, M02 trong [golden_vi.yaml](../../../eval/datasets/golden_vi.yaml). Giữ ngày UTC, ngưỡng tồn kho 3 và glossary. Dùng 41 ví dụ seed, vector Qwen trong cache cho mẫu, gọi Qwen cho câu hỏi và tìm cosine chính xác trong bộ nhớ. Không đo độ trễ mạng Supabase hay HNSW thật. Gọi riêng bước sinh SQL theo định dạng của PreviewModel. Mỗi cấu hình chạy một lần mỗi câu, không cố định seed sinh văn bản.

| Mã | Cấu hình | Tổng input | Cache hit | Chưa cache | Output | Thời gian trung bình |
|---|---|---:|---:|---:|---:|---:|
| A | Tái hiện bố cục trước #54, context và ngày trong user | 57.576 | 8.555 | 49.021 | 1.147 | 2,52 s |
| B | P1, context và ngày trong system, ví dụ thay đổi | 57.678 | 0 | 57.678 | 1.146 | 2,59 s |
| D | Đối chứng chẩn đoán, system cố định, không có ví dụ | 53.909 | 44.790 | 9.119 | 864 | 2,39 s |
| E | Thử giữ schema và glossary trong system, chuyển 3 ví dụ sang user | 57.502 | 44.770 | 12.732 | 1.155 | 2,77 s |

A/B đổi thứ tự theo từng câu. D chạy riêng. D không tương đương về thông tin với B. D cho thấy cơ chế cache có thể hoạt động khi phần chung ổn định. Năm lượt sau lượt đầu đều trúng 8.958 token. B không có lượt trúng trong mẫu nhỏ này. Chưa cô lập được ảnh hưởng của định tuyến gateway, tuổi cache hay tải hệ thống. Chưa đủ dữ liệu để kết luận về tốc độ.

**Công thức.** Tỷ lệ trúng = tổng prompt_tokens_details.cached_tokens / tổng prompt_tokens. Chưa cache = prompt_tokens − cached_tokens. So B với A, input tăng 102 token (0,18%), phần chưa cache tăng 8.657 (17,7%). Không cộng token cache vào input lần nữa. Cần biểu giá đọc cache, ghi cache, input thường, output và quy tắc tính phí của tài khoản để suy ra chi phí. Chưa đo planner, embedding, sửa SQL, tóm tắt hay chi phí cả phiên. Không khẳng định đã tiết kiệm tiền.

**Thử tách riêng phần thay đổi.** E dùng đúng cùng ID và thứ tự ví dụ với B. Đưa chúng sang tin nhắn user, giữ schema, ngày và glossary trong system. E01 chưa có cache, các lượt sau trúng 8.954 token mỗi lượt. So với B, tổng input giảm 176 (0,31%), token chưa cache giảm 44.946 (77,9%) và output tăng 9. Thời gian trung bình đo được là 2,77 giây so với 2,59 giây. Không có bằng chứng tăng tốc. Chưa so kết quả SQL của E với B. Chỉ cân nhắc thay prompt khi kiểm chứng độ đúng trên tập lớn hơn và đối chiếu giá thực tế. E là phép thử riêng, chưa sửa backend.

## Phép đo 2 · Kiểm soát kho mẫu

Mẫu đã duyệt đang bật mới được dùng. Tắt là giữ bản ghi và loại khỏi truy xuất. Bật lại kiểm tra SQL và tạo lại vector. Từ chối là trạng thái kết thúc, PATCH không thể đưa rejected vào sử dụng. Chưa có API xóa hẳn, TTL hay quota. Khóa SQL chặn trùng kể cả rejected và disabled. Số mẫu đưa vào prompt bị giới hạn, dung lượng kho vẫn có thể tăng. Xem [migration 009](https://github.com/thanhpro82/QueryPilot-BE/blob/e3bdd56/migrations/009_feedback_review.sql).

Chọn FS21 vì đứng trong top 3 của nhiều câu nhất trong nhóm thử. Câu mẫu là “Mỗi tháng trong quý 3/2025 có bao nhiêu người mua hàng?”. Cấu hình C bỏ riêng FS21 trong bộ nhớ, giữ nguyên các yếu tố còn lại của B. Chỉ sinh lại và so kết quả trên bốn câu đổi danh sách ví dụ. E03, M02 giữ nguyên top 3 nên không đo EX. Chạy SQL chuẩn và SQL dự đoán bằng Warehouse, không tự duyệt truy vấn lớn. Có 11 job đọc hoàn tất, dùng lại một kết quả khi SQL giống nhau, tổng processed_bytes 3.623.806. Đây là byte xử lý, không phải byte tính phí. Audit ở local, không ghi Supabase.

| Mã | Nội dung | B có FS21 | C bỏ FS21 |
|---|---|---|---|
| E01 | Đếm đơn tháng 9/2025 | Đúng | Đúng |
| E02 | GMV tháng 9/2025 | Đúng | Đúng |
| E04 | Khách mới quý III/2025 | Đúng | Đúng |
| M01 | Doanh thu theo danh mục quý III/2025 | Đúng | Đúng |

Theo [results_match](../../../src/querypilot/evaluation/scoring.py), EX là tỷ lệ kết quả thực thi khớp đáp án chuẩn. EX của B và C đều 4/4. Bốn câu B dùng 38.629 token đầu vào, C dùng 38.851. Kho ít hơn một mẫu vẫn có thể đưa ví dụ dài hơn vào prompt. Đây là một lần thử tắt mẫu có sẵn, không phải phép thử mọi mẫu phản hồi mới hoặc hiệu năng pgvector khi kho tăng lớn.

Khi duyệt một mẫu mới, nên chạy đối chứng trên cùng phiên bản dữ liệu với mẫu tắt và bật, giữ nguyên model, vai trò và ngưỡng. So cả câu cùng ý và câu dễ nhầm, kiểm tra câu đúng thành sai, câu sai thành đúng, thời gian và token. Nếu mẫu gây sai lệch, Admin có thể tắt để kiểm tra lại. Đây là cách nghiệm thu thủ công, P1 chưa tự động xếp hạng hay xóa mẫu.

**Bối cảnh lịch sử.** [Thí nghiệm #21](../issue-21/rag-ablation.md) ghi nhận 31/51 đúng khi dùng schema đầy đủ và 41/51 khi thêm ví dụ. Thử nghiệm đó dùng Gemini, embedding khác và kho 28 mẫu. Không thể gán mức tăng cho một ví dụ riêng hay cho bản P1 hiện tại.
