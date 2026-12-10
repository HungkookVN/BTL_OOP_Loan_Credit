"""Một kỳ trả nợ trong lịch trả nợ"""

from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from app.config import get_decimal, get_int
from app.domain.common.enums import InstallmentStatus
from app.domain.common.exceptions import InvalidPaymentError
from app.domain.servicing.formatting import format_money
from app.domain.servicing.penalty import PenaltyCharge

_ZERO = Decimal("0")


def _check_money(value: Decimal, name: str) -> Decimal:
    """Bảo đảm `value` là Decimal không âm (cấm float để khỏi sai số)."""
    if not isinstance(value, Decimal):
        raise ValueError(f"{name} phải là Decimal, nhận được {type(value).__name__}")
    if value < _ZERO:
        raise ValueError(f"{name} không được âm, nhận được {format_money(value)}")
    return value


class Installment:
    """Một kỳ trả nợ trong lịch trả nợ.

    Thuộc tính:
        no: số thứ tự kỳ, bắt đầu từ 1.
        due_date: ngày đến hạn phải trả.
        principal: số tiền gốc phải trả trong kỳ.
        interest: số tiền lãi phải trả trong kỳ.
        paid_principal / paid_interest: số gốc / lãi đã trả thực tế (không vượt quá số phải trả).
        paid_penalty: tổng tiền phạt quá hạn khách đã trả cho kỳ này (BR07).
        status: trạng thái kỳ (UNPAID / PARTIAL / PAID), tự suy ra từ số đã trả nên
            không có setter; chỉ đổi qua pay_interest() và pay_principal().

    Lưu ý: thứ tự phân bổ tiền thu (phạt → lãi → gốc, BR06) do Payment.allocate() quyết định.
    Lớp này chỉ ghi nhận số đã trả cho từng phần và chặn số tiền sai.
    """

    def __init__(
        self,
        no: int,
        due_date: date,
        principal: Decimal,
        interest: Decimal,
        paid_principal: Decimal = _ZERO,
        paid_interest: Decimal = _ZERO,
        paid_penalty: Decimal = _ZERO,
    ) -> None:
        if not isinstance(no, int) or isinstance(no, bool) or no < 1:
            raise ValueError(f"Số thứ tự kỳ phải là số nguyên từ 1 trở lên, nhận được {no!r}")
        if not isinstance(due_date, date):
            raise ValueError(f"Ngày đến hạn phải là kiểu date, nhận được {due_date!r}")
        self.__no = no
        self.__due_date = due_date
        self.__principal = _check_money(principal, "Tiền gốc của kỳ")
        self.__interest = _check_money(interest, "Tiền lãi của kỳ")
        self.__paid_principal = _check_money(paid_principal, "Gốc đã trả")
        self.__paid_interest = _check_money(paid_interest, "Lãi đã trả")
        self.__paid_penalty = _check_money(paid_penalty, "Phạt đã trả")
        if self.__paid_principal > self.__principal:
            raise ValueError("Gốc đã trả không được lớn hơn gốc phải trả của kỳ")
        if self.__paid_interest > self.__interest:
            raise ValueError("Lãi đã trả không được lớn hơn lãi phải trả của kỳ")

    @property
    def no(self) -> int:
        return self.__no

    @property
    def due_date(self) -> date:
        return self.__due_date

    @property
    def principal(self) -> Decimal:
        return self.__principal

    @property
    def interest(self) -> Decimal:
        return self.__interest

    @property
    def paid_principal(self) -> Decimal:
        return self.__paid_principal

    @property
    def paid_interest(self) -> Decimal:
        return self.__paid_interest

    @property
    def paid_penalty(self) -> Decimal:
        return self.__paid_penalty

    @property
    def remaining_principal(self) -> Decimal:
        """Gốc còn phải trả của kỳ."""
        return self.__principal - self.__paid_principal

    @property
    def remaining_interest(self) -> Decimal:
        """Lãi còn phải trả của kỳ."""
        return self.__interest - self.__paid_interest

    @property
    def total_due(self) -> Decimal:
        """Tổng gốc + lãi phải trả của kỳ (chưa tính tiền phạt)."""
        return self.__principal + self.__interest

    @property
    def status(self) -> InstallmentStatus:
        """Trạng thái kỳ, suy ra từ số đã trả."""
        if self.remaining_principal == _ZERO and self.remaining_interest == _ZERO:
            return InstallmentStatus.PAID
        if self.__paid_principal > _ZERO or self.__paid_interest > _ZERO:
            return InstallmentStatus.PARTIAL
        return InstallmentStatus.UNPAID

    def is_paid(self) -> bool:
        """Kỳ đã trả đủ gốc và lãi chưa."""
        return self.status == InstallmentStatus.PAID

    def is_overdue(self, as_of: date) -> bool:
        """Kỳ quá hạn tại ngày `as_of`: chưa trả đủ và đã qua ngày đến hạn."""
        return not self.is_paid() and as_of > self.__due_date

    def days_overdue(self, as_of: date) -> int:
        """Số ngày quá hạn của kỳ tại ngày `as_of`; 0 nếu chưa quá hạn hoặc đã trả đủ."""
        return (as_of - self.__due_date).days if self.is_overdue(as_of) else 0

    def penalty(self, as_of: date, annual_rate: Decimal) -> PenaltyCharge:
        """BR07 – Tiền phạt quá hạn của kỳ tại ngày `as_of`.

        Công thức: phạt = gốc quá hạn × penalty_rate_multiplier (150%) × lãi suất năm
        × số ngày quá hạn / days_per_year (365); làm tròn đến 1 đồng ở bước cuối.
        Gốc quá hạn là gốc còn phải trả của kỳ. Phạt còn phải trả = phạt phát sinh − phạt đã trả.

        Lưu ý: phạt luôn tính trên gốc còn lại tại `as_of`. Vì BR06 bắt trả phạt trước gốc, nên
        khi khách bắt đầu trả gốc của kỳ thì phạt tới ngày đó đã trả xong.

        Args:
            as_of: ngày tính phạt.
            annual_rate: lãi suất năm của khoản vay (Loan.annual_rate).
        """
        days = self.days_overdue(as_of)
        overdue_principal = self.remaining_principal if days > 0 else _ZERO
        accrued = _ZERO
        if days > 0:
            multiplier = get_decimal("servicing", "penalty_rate_multiplier")
            days_per_year = get_int("servicing", "days_per_year")
            raw = overdue_principal * multiplier * annual_rate * days / days_per_year
            accrued = raw.quantize(Decimal("1"), rounding=ROUND_HALF_UP)
        return PenaltyCharge(
            self.__no, as_of, days, overdue_principal, accrued, self.__paid_penalty
        )

    def pay_penalty(self, amount: Decimal) -> None:
        """Ghi nhận trả tiền phạt cho kỳ này.

        Kỳ không tự biết lãi suất và ngày tính phạt, nên việc kiểm tra số tiền không vượt phạt
        còn phải trả do Loan.record_payment() làm trước khi gọi hàm này.

        Raises:
            InvalidPaymentError: số tiền không dương.
        """
        if not isinstance(amount, Decimal) or amount <= _ZERO:
            raise InvalidPaymentError(f"Số tiền trả phạt phải là số dương, nhận được {amount!r}")
        self.__paid_penalty += amount

    def pay_interest(self, amount: Decimal) -> None:
        """Ghi nhận trả lãi cho kỳ này.

        Raises:
            InvalidPaymentError: số tiền không dương hoặc lớn hơn lãi còn phải trả.
        """
        self.__check_payment(amount, self.remaining_interest, "lãi")
        self.__paid_interest += amount

    def pay_principal(self, amount: Decimal) -> None:
        """Ghi nhận trả gốc cho kỳ này.

        Raises:
            InvalidPaymentError: số tiền không dương hoặc lớn hơn gốc còn phải trả.
        """
        self.__check_payment(amount, self.remaining_principal, "gốc")
        self.__paid_principal += amount

    @staticmethod
    def __check_payment(amount: Decimal, remaining: Decimal, label: str) -> None:
        if not isinstance(amount, Decimal) or amount <= _ZERO:
            raise InvalidPaymentError(f"Số tiền trả {label} phải là số dương, nhận được {amount!r}")
        if amount > remaining:
            raise InvalidPaymentError(
                f"Số tiền trả {label} {format_money(amount)} vượt số {label} còn phải trả "
                f"{format_money(remaining)}"
            )

    def to_dict(self) -> dict:
        return {
            "no": self.__no,
            "due_date": self.__due_date.isoformat(),
            "principal": str(self.__principal),
            "interest": str(self.__interest),
            "paid_principal": str(self.__paid_principal),
            "paid_interest": str(self.__paid_interest),
            "paid_penalty": str(self.__paid_penalty),
            "status": self.status.value,  # chỉ để dễ đọc file; from_dict tự suy lại
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Installment":
        return cls(
            no=data["no"],
            due_date=date.fromisoformat(data["due_date"]),
            principal=Decimal(data["principal"]),
            interest=Decimal(data["interest"]),
            paid_principal=Decimal(data["paid_principal"]),
            paid_interest=Decimal(data["paid_interest"]),
            paid_penalty=Decimal(data.get("paid_penalty", "0")),  # file cũ chưa có khoá này
        )
