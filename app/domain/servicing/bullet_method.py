"""Phương thức trả lãi hàng tháng, gốc cuối kỳ – demo mở rộng mẫu Template Method."""

from decimal import Decimal

from app.domain.servicing.repayment_method import RepaymentMethod

_ZERO = Decimal("0")


class BulletMethod(RepaymentMethod):
    """Trả lãi hàng tháng, gốc trả một lần ở kỳ cuối (bullet).

    Demo mở rộng Template Method: chỉ viết lớp con và cài hook _principal_for(), không sửa
    RepaymentMethod.generate(). Khung generate() vốn đã dồn toàn bộ gốc còn lại vào kỳ cuối,
    nên chỉ cần trả gốc 0 cho các kỳ trước; dư nợ không giảm nên lãi các kỳ bằng nhau.

    Hằng số lớp:
        NAME: "bullet", được ghi vào RepaymentSchedule.method_name.
    """

    NAME = "bullet"

    def _principal_for(self, k: int, remaining: Decimal, interest: Decimal) -> Decimal:
        return _ZERO
