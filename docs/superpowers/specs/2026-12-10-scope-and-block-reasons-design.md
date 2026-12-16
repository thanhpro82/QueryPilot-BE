# Nhận biết câu ngoài luồng và báo rõ lý do chặn

- Ngày: 10/12/2026 · Người làm: Vũ · Nguồn: góp ý demo 10/12 (`docs/reports/demo-10-12/gop-y-demo.md`)
- Liên quan: US-15 AC2, US-16 AC1, US-17 AC1 (`docs/user_stories.md`), QC-09 (`docs/business_glossary.md`)

## Vấn đề

1. Không có nhóm "ngoài phạm vi sản phẩm". Câu "thời tiết hôm nay" do model tự xử lý, khi hỏi lại, khi giải thích.
2. Mọi lượt bị chặn chỉ nhận một câu chung: "Truy vấn yêu cầu dữ liệu hoặc thao tác không được phép." hay "Truy vấn vượt giới hạn dung lượng quét." Lệch US-15/16/17.
3. Lời hỏi lại đôi khi lộ tên cột (`shipped_at`, `users.traffic_source`) và luôn cố định tiếng Việt.

## Thiết kế

Giữ nguyên mã lỗi và trường JSON trong `api_spec.md`; chỉ thay nội dung `error.message`. FE không phải sửa.

| Nhóm | Ai nhận ra | Trạng thái, mã | Lời báo (code viết sẵn, không để model tự viết) |
| :--- | :--- | :--- | :--- |
| Lệnh ghi | Planner (`reason=write`), luật SQL (câu lệnh không phải SELECT) | `blocked`, `ACCESS_DENIED` | "QueryPilot chỉ hỗ trợ đọc và phân tích dữ liệu." + gợi ý |
| Dữ liệu cá nhân, giá vốn | Planner (`reason=sensitive`), luật SQL (cột QC-09) | `blocked`, `ACCESS_DENIED` | Nêu loại dữ liệu bị bảo vệ + gợi ý số liệu tổng hợp |
| Cột/bảng Admin tắt | Luật SQL (cột có trong danh sách công khai nhưng đang tắt) | `blocked`, `ACCESS_DENIED` | "Quản trị viên đang tắt dữ liệu này" |
| Chi tiết từng phiên web | Luật SQL (luật bảng `events`) | `blocked`, `ACCESS_DENIED` | Chỉ xem số tổng hợp theo nhóm |
| Hệ thống chưa tạo được SQL hợp lệ | Luật SQL (cú pháp, hàm lạ), lỗi cú pháp | `blocked`, `ACCESS_DENIED`/`INVALID_REQUEST` | Không đổ lỗi cho người dùng, gợi ý diễn đạt lại |
| Vượt trần chi phí | Dry-run | `blocked`, `COST_LIMIT` | Dung lượng ước tính, trần cho phép, 3 gợi ý thu hẹp |
| Ngoài phạm vi sản phẩm | Planner (`out_of_scope=true`) | `blocked`, `INVALID_REQUEST` | Nêu QueryPilot trả lời được gì, kèm ví dụ |
| Dữ liệu kho không có | Planner (`summary`), như cũ | `blocked`, `INVALID_REQUEST` | Model viết, gợi ý câu thay thế |

- `PolicyDenied` mang thêm `kind`; `ScanPreview` mang `message`. Lý do gốc tiếng Anh chỉ ghi log.
- Prompt: lời hỏi lại, giải thích, nhận định viết theo ngôn ngữ người dùng, không nhắc tên bảng, cột, SQL.
- Bộ câu test thêm nhóm K (ngoài phạm vi sản phẩm) để đo tỷ lệ phân loại đúng.

## Ngoài phạm vi

- Lời báo cố định chỉ có tiếng Việt (sản phẩm cho doanh nghiệp Việt). Phần model viết theo ngôn ngữ người dùng.
- Tự sửa SQL khi luật chặn nhầm (P1).
