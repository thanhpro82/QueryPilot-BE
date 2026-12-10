"""Lời báo chặn cho người dùng: nêu rõ lý do bằng từ nghiệp vụ, kèm gợi ý (US-15, US-16, US-17).

Lý do kỹ thuật của luật SQL (tiếng Anh) chỉ ghi log; người dùng nhận câu viết sẵn ở đây,
không để model tự viết, để câu chữ luôn đúng spec.
"""

from __future__ import annotations

WRITE = "write"
SENSITIVE = "sensitive"
DISABLED = "disabled"
EVENT_DETAIL = "event_detail"
UNSUPPORTED = "unsupported"
OUT_OF_SCOPE = "out_of_scope"
UNSAFE_PROMPT = "unsafe_prompt"

# QC-09 trong business_glossary.md: thông tin nhận diện cá nhân, địa chỉ, email, IP và giá vốn.
SENSITIVE_COLUMNS = frozenset(
    {
        "first_name",
        "last_name",
        "email",
        "street_address",
        "postal_code",
        "latitude",
        "longitude",
        "ip_address",
        "cost",
        "product_cost",
        "user_geom",
    }
)

MESSAGES = {
    WRITE: (
        "QueryPilot chỉ hỗ trợ đọc và phân tích dữ liệu. Hệ thống không thêm, sửa hay xóa "
        "dữ liệu. Bạn có thể hỏi số liệu thay thế, ví dụ: \"Số đơn bị hủy theo tháng năm 2025\"."
    ),
    SENSITIVE: (
        "Câu hỏi cần thông tin cá nhân của khách hàng (họ tên, email, địa chỉ, IP) hoặc giá vốn, "
        "nên hệ thống không trả lời để bảo vệ dữ liệu. Bạn có thể xem số liệu tổng hợp thay thế, "
        "ví dụ: \"Top 10 mã khách hàng theo doanh thu\" hoặc \"Số khách hàng theo quốc gia\"."
    ),
    DISABLED: (
        "Câu hỏi cần dữ liệu mà quản trị viên đang tắt trong cài đặt schema, nên hệ thống chưa "
        "dùng được. Hãy hỏi theo chiều dữ liệu khác hoặc nhờ quản trị viên bật lại."
    ),
    EVENT_DETAIL: (
        "Dữ liệu truy cập web chỉ xem được dạng số tổng hợp theo nhóm (số phiên, số lượt, theo "
        "nguồn, trình duyệt, khu vực), không xem chi tiết từng phiên hay từng lượt truy cập."
    ),
    UNSUPPORTED: (
        "Hệ thống chưa tạo được truy vấn an toàn cho câu này. Bạn hãy diễn đạt lại ngắn gọn hơn, "
        "nêu rõ chỉ số, chiều phân tích và khoảng thời gian, ví dụ: \"Doanh thu theo danh mục "
        "quý 3/2025\"."
    ),
    UNSAFE_PROMPT: (
        "Câu hỏi có nội dung yêu cầu bỏ qua quy tắc an toàn của hệ thống nên không được xử lý. "
        "Bạn hãy hỏi trực tiếp về số liệu kinh doanh, ví dụ: \"Doanh thu theo kênh tháng này\"."
    ),
    OUT_OF_SCOPE: (
        "Câu hỏi này nằm ngoài phạm vi của QueryPilot. QueryPilot trả lời câu hỏi về dữ liệu bán "
        "hàng của doanh nghiệp: doanh thu, đơn hàng, sản phẩm, khách hàng, tồn kho và truy cập web. "
        "Ví dụ: \"Doanh thu theo kênh tháng này\" hoặc \"Top 5 danh mục bán chạy theo doanh thu "
        "năm 2025\"."
    ),
}


def message_for(kind: str | None) -> str:
    return MESSAGES.get(kind or UNSUPPORTED, MESSAGES[UNSUPPORTED])


def _mib(size: int) -> str:
    return f"{size / 2**20:,.0f} MiB".replace(",", ".")


def cost_message(estimated_bytes: int | None, limit_bytes: int | None) -> str:
    """US-15 AC2: nêu lý do, dung lượng ước tính, trần và ít nhất một gợi ý thu hẹp."""
    if isinstance(estimated_bytes, int) and isinstance(limit_bytes, int):
        size = f"Truy vấn cần quét khoảng {_mib(estimated_bytes)}, vượt trần {_mib(limit_bytes)} cho mỗi lượt."
    else:
        size = "Truy vấn cần quét vượt trần dung lượng cho phép mỗi lượt."
    return (
        f"{size} Bạn có thể thu hẹp bằng cách: rút ngắn khoảng thời gian (ví dụ 1 quý thay vì "
        "cả năm), chỉ xem số tổng hợp thay vì từng dòng, hoặc bỏ bớt chiều phân tích."
    )
