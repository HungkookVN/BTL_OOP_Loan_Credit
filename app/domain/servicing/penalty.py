"""Khoản phạt quá hạn của một kỳ trả nợ (Phân hệ 2 – BR07)."""

from datetime import date
from decimal import Decimal

from app.domain.servicing.formatting import format_money


class PenaltyCharge:
    """Khoản phạt quá hạn còn phải trả của một kỳ tại một ngày nhất định.

    Đối tượng giá trị (chỉ đọc): được tính lại mỗi khi cần từ Installment.penalty(as_of, ...),
    không lưu xuống file. Số phạt đã trả được lưu ở Installment.paid_penalty.

    Thuộc tính:
        installment_no: số thứ tự kỳ bị phạt.
        as_of: ngày tính phạt.
        days_overdue: số ngày quá hạn của kỳ tính đến `as_of`.
        overdue_principal: gốc quá hạn (gốc còn phải trả của kỳ) dùng để tính phạt.
        accrued: tổng tiền phạt phát sinh tới `as_of` theo công thức BR07.
        paid: số tiền phạt khách đã trả cho kỳ này.
        amount: tiền phạt còn phải trả = accrued − paid (không âm).
    """

    def __init__(
        self,
        installment_no: int,
        as_of: date,
        days_overdue: int,
        overdue_principal: Decimal,
        accrued: Decimal,
        paid: Decimal,
    ) -> None:
        if not isinstance(installment_no, int) or installment_no < 1:
            raise ValueError(f"Số kỳ bị phạt không hợp lệ: {installment_no!r}")
        if not isinstance(days_overdue, int) or days_overdue < 0:
            raise ValueError(f"Số ngày quá hạn không hợp lệ: {days_overdue!r}")
        self.__installment_no = installment_no
        self.__as_of = as_of
        self.__days_overdue = days_overdue
        self.__overdue_principal = overdue_principal
        self.__accrued = accrued
        self.__paid = paid

    @property
    def installment_no(self) -> int:
        return self.__installment_no

    @property
    def as_of(self) -> date:
        return self.__as_of

    @property
    def days_overdue(self) -> int:
        return self.__days_overdue

    @property
    def overdue_principal(self) -> Decimal:
        return self.__overdue_principal

    @property
    def accrued(self) -> Decimal:
        return self.__accrued

    @property
    def paid(self) -> Decimal:
        return self.__paid

    @property
    def amount(self) -> Decimal:
        """Tiền phạt còn phải trả."""
        return max(self.__accrued - self.__paid, Decimal("0"))

    def __repr__(self) -> str:
        return (
            f"PenaltyCharge(kỳ {self.__installment_no}, {self.__days_overdue} ngày, "
            f"còn phạt {format_money(self.amount)})"
        )
