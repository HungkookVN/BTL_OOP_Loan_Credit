"""Phương thức trả nợ"""

import calendar
from abc import ABC, abstractmethod
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from app.domain.servicing.installment import Installment
from app.domain.servicing.schedule import RepaymentSchedule

_ZERO = Decimal("0")
_MONTHS_PER_YEAR = Decimal(12)


def _round_money(value: Decimal) -> Decimal:
    """Làm tròn đến 1 đồng. Chỉ gọi ở bước cuối của mỗi kỳ để khỏi tích luỹ sai số."""
    return value.quantize(Decimal("1"), rounding=ROUND_HALF_UP)


def _add_months(start: date, months: int) -> date:
    """Cộng `months` tháng vào `start`, giữ nguyên ngày; tháng ngắn hơn thì lấy ngày cuối tháng.

    Tính từ ngày giải ngân cho từng kỳ (không cộng dồn kỳ trước) để ngày không bị trôi:
    31/01 → 28/02 → 31/03.
    """
    total = start.year * 12 + (start.month - 1) + months
    year, month_index = divmod(total, 12)
    month = month_index + 1
    day = min(start.day, calendar.monthrange(year, month)[1])
    return date(year, month, day)


def _validate_terms(
    principal: Decimal, annual_rate: Decimal, term_months: int, disbursed_on: date
) -> None:
    if not isinstance(principal, Decimal) or principal <= _ZERO:
        raise ValueError(f"Số tiền vay phải là Decimal dương, nhận được {principal!r}")
    if not isinstance(annual_rate, Decimal) or annual_rate < _ZERO:
        raise ValueError(f"Lãi suất năm phải là Decimal không âm, nhận được {annual_rate!r}")
    if not isinstance(term_months, int) or isinstance(term_months, bool) or term_months < 1:
        raise ValueError(f"Kỳ hạn phải là số nguyên từ 1 tháng trở lên, nhận được {term_months!r}")
    if not isinstance(disbursed_on, date):
        raise ValueError(f"Ngày giải ngân phải là kiểu date, nhận được {disbursed_on!r}")


class RepaymentMethod(ABC):
    """Phương thức trả nợ – lớp cha.

    Vai trò trong mẫu Template Method:
        - generate(): phương thức khung (cố định), sinh lịch trả nợ qua các bước chung:
          kiểm tra đầu vào → tính lãi từng kỳ → lấy gốc từng kỳ → dồn phần lệch vào kỳ cuối.
        - _prepare(): hook tuỳ chọn, chạy một lần trước vòng lặp (mặc định không làm gì).
        - _principal_for(): hook bắt buộc, mỗi phương thức trả nợ tính gốc của kỳ theo cách riêng.

    Hằng số lớp:
        NAME: mã của phương thức, được ghi vào RepaymentSchedule.method_name.
    """

    NAME: str = ""

    def generate(
        self,
        principal: Decimal,
        annual_rate: Decimal,
        term_months: int,
        disbursed_on: date,
    ) -> RepaymentSchedule:
        """UC06 – Sinh lịch trả nợ.

        Args:
            principal: số tiền giải ngân (VND).
            annual_rate: lãi suất năm dạng thập phân, Decimal("0.12") = 12%/năm.
            term_months: số tháng vay, cũng là số kỳ trả nợ.
            disbursed_on: ngày giải ngân; kỳ k đến hạn sau ngày này k tháng.

        Raises:
            ValueError: đầu vào sai kiểu hoặc sai miền giá trị.
        """
        _validate_terms(principal, annual_rate, term_months, disbursed_on)
        monthly_rate = annual_rate / _MONTHS_PER_YEAR
        self._prepare(principal, monthly_rate, term_months)

        installments: list[Installment] = []
        remaining = principal
        for k in range(1, term_months + 1):
            interest = _round_money(remaining * monthly_rate)
            if k == term_months:
                # Kỳ cuối gánh toàn bộ phần lệch làm tròn để tổng gốc đúng bằng số tiền vay.
                principal_k = remaining
            else:
                raw = self._principal_for(k, remaining, interest)
                principal_k = min(max(raw, _ZERO), remaining)
            installments.append(Installment(k, _add_months(disbursed_on, k), principal_k, interest))
            remaining -= principal_k
        return RepaymentSchedule(self.NAME, installments)

    def _prepare(self, principal: Decimal, monthly_rate: Decimal, term_months: int) -> None:
        """Hook tuỳ chọn: tính trước các đại lượng dùng chung cho mọi kỳ."""

    @abstractmethod
    def _principal_for(self, k: int, remaining: Decimal, interest: Decimal) -> Decimal:
        """Hook bắt buộc: gốc phải trả ở kỳ `k` (không phải kỳ cuối).

        Args:
            k: số thứ tự kỳ.
            remaining: dư nợ gốc đầu kỳ.
            interest: lãi của kỳ này, đã làm tròn.
        """


class AnnuityMethod(RepaymentMethod):
    """Trả góp đều: mỗi kỳ trả cùng một số tiền (gốc + lãi), lãi giảm dần, gốc tăng dần.

    Công thức: A = P · r / (1 − (1 + r)^−n), với P là số tiền vay, r là lãi suất tháng,
    n là số kỳ. Khi lãi suất bằng 0 thì A = P / n.

    Thuộc tính:
        payment: số tiền cố định phải trả mỗi kỳ, đã làm tròn đến 1 đồng; tính trong _prepare().
    """

    NAME = "annuity"

    def __init__(self) -> None:
        self.__payment = _ZERO

    def _prepare(self, principal: Decimal, monthly_rate: Decimal, term_months: int) -> None:
        if monthly_rate == _ZERO:
            payment = principal / term_months
        else:
            payment = principal * monthly_rate / (1 - (1 + monthly_rate) ** -term_months)
        self.__payment = _round_money(payment)

    def _principal_for(self, k: int, remaining: Decimal, interest: Decimal) -> Decimal:
        return self.__payment - interest


class EqualPrincipalMethod(RepaymentMethod):
    """Gốc đều: mỗi kỳ trả cùng một số tiền gốc, lãi tính trên dư nợ nên giảm dần theo kỳ.

    Thuộc tính:
        base_principal: số gốc cố định mỗi kỳ = số tiền vay / số kỳ, làm tròn đến 1 đồng;
            kỳ cuối bù phần lệch.
    """

    NAME = "equal_principal"

    def __init__(self) -> None:
        self.__base_principal = _ZERO

    def _prepare(self, principal: Decimal, monthly_rate: Decimal, term_months: int) -> None:
        self.__base_principal = _round_money(principal / term_months)

    def _principal_for(self, k: int, remaining: Decimal, interest: Decimal) -> Decimal:
        return self.__base_principal
