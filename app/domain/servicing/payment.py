"""Giao dịch thu nợ (Phân hệ 2 – Giải ngân & Thu nợ)."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from app.domain.common.exceptions import InvalidPaymentError, InvalidStateTransitionError
from app.domain.servicing.formatting import format_money
from app.domain.servicing.loan import Loan
from app.domain.servicing.validation import check_id
from app.repositories.base import ISerializable

_ZERO = Decimal("0")


@dataclass(frozen=True)
class AllocationLine:
    """Phần tiền của một giao dịch được chia vào một kỳ.

    Thuộc tính:
        installment_no: số thứ tự kỳ nhận tiền.
        penalty / interest / principal: số tiền trả phạt / lãi / gốc cho kỳ đó.
    """

    installment_no: int
    penalty: Decimal
    interest: Decimal
    principal: Decimal

    @property
    def total(self) -> Decimal:
        return self.penalty + self.interest + self.principal

    def to_dict(self) -> dict:
        return {
            "installment_no": self.installment_no,
            "penalty": str(self.penalty),
            "interest": str(self.interest),
            "principal": str(self.principal),
        }

    @classmethod
    def from_dict(cls, data: dict) -> "AllocationLine":
        return cls(
            installment_no=data["installment_no"],
            penalty=Decimal(data["penalty"]),
            interest=Decimal(data["interest"]),
            principal=Decimal(data["principal"]),
        )


class Payment(ISerializable):
    """Một lần khách trả tiền cho khoản vay tại quầy.

    Thuộc tính:
        payment_id: mã giao dịch, dạng GDxxxx.
        loan_id: mã khoản vay được trả, dạng KVxxxx (tham chiếu bằng mã, không lồng Loan).
        amount: số tiền khách nộp (VND), phải lớn hơn 0.
        paid_on: ngày nộp tiền.
        teller_id: mã giao dịch viên thu tiền, dạng NVxxxx.
        lines: kết quả phân bổ, mỗi dòng là phần tiền vào một kỳ; rỗng khi chưa allocate().
        penalty_paid / interest_paid / principal_paid: tổng phạt / lãi / gốc đã trả trong
            giao dịch này.
    """

    def __init__(
        self,
        payment_id: str,
        loan_id: str,
        amount: Decimal,
        paid_on: date,
        teller_id: str,
        lines: tuple[AllocationLine, ...] = (),
    ) -> None:
        self.__payment_id = check_id(payment_id, "GD", "Mã giao dịch")
        self.__loan_id = check_id(loan_id, "KV", "Mã khoản vay")
        self.__teller_id = check_id(teller_id, "NV", "Mã giao dịch viên")
        if not isinstance(amount, Decimal) or amount <= _ZERO:
            raise InvalidPaymentError(f"Số tiền thanh toán phải lớn hơn 0, nhận được {amount!r}")
        if not isinstance(paid_on, date):
            raise ValueError(f"Ngày thanh toán phải là kiểu date, nhận được {paid_on!r}")
        self.__amount = amount
        self.__paid_on = paid_on
        self.__lines = tuple(lines)

    @property
    def entity_id(self) -> str:
        """Mã định danh theo hợp đồng ISerializable – chính là mã giao dịch."""
        return self.__payment_id

    @property
    def payment_id(self) -> str:
        return self.__payment_id

    @property
    def loan_id(self) -> str:
        return self.__loan_id

    @property
    def amount(self) -> Decimal:
        return self.__amount

    @property
    def paid_on(self) -> date:
        return self.__paid_on

    @property
    def teller_id(self) -> str:
        return self.__teller_id

    @property
    def lines(self) -> tuple[AllocationLine, ...]:
        return self.__lines

    @property
    def penalty_paid(self) -> Decimal:
        return sum((line.penalty for line in self.__lines), _ZERO)

    @property
    def interest_paid(self) -> Decimal:
        return sum((line.interest for line in self.__lines), _ZERO)

    @property
    def principal_paid(self) -> Decimal:
        return sum((line.principal for line in self.__lines), _ZERO)

    def is_allocated(self) -> bool:
        """Giao dịch đã được phân bổ vào khoản vay chưa."""
        return bool(self.__lines)

    def allocate(self, loan: Loan) -> None:
        """BR06 – Phân bổ tiền thu theo thứ tự phạt → lãi → gốc, kỳ cũ trả trước.

        Lần lượt từ kỳ 1, mỗi kỳ trả hết phạt rồi lãi rồi gốc, còn tiền mới sang kỳ sau. Tính
        xong cả bảng phân bổ rồi mới ghi vào khoản vay, để lỗi không làm khoản vay bị ghi dở.
        Phạt tính tại ngày nộp tiền `paid_on`.

        Raises:
            InvalidStateTransitionError: giao dịch đã phân bổ rồi, hoặc khoản vay đã tất toán.
            InvalidPaymentError: khoản vay không khớp, hoặc số tiền vượt tổng nợ còn lại.
        """
        if self.is_allocated():
            raise InvalidStateTransitionError(f"Giao dịch {self.__payment_id} đã được phân bổ")
        if loan.loan_id != self.__loan_id:
            raise InvalidPaymentError(
                f"Giao dịch {self.__payment_id} thuộc khoản vay {self.__loan_id}, "
                f"không phải {loan.loan_id}"
            )
        if loan.is_settled():
            raise InvalidStateTransitionError(
                f"Khoản vay {loan.loan_id} đã tất toán, không nhận thanh toán nữa"
            )
        total_due = loan.total_outstanding(self.__paid_on)
        if self.__amount > total_due:
            raise InvalidPaymentError(
                f"Số tiền {format_money(self.__amount)} vượt tổng nợ còn lại "
                f"{format_money(total_due)} của khoản vay {loan.loan_id}"
            )

        left = self.__amount
        lines: list[AllocationLine] = []
        for installment in loan.schedule.installments:
            if left == _ZERO:
                break
            parts = []
            for owed in (
                installment.penalty(self.__paid_on, loan.annual_rate).amount,
                installment.remaining_interest,
                installment.remaining_principal,
            ):
                part = min(left, owed)
                parts.append(part)
                left -= part
            line = AllocationLine(installment.no, *parts)
            if line.total > _ZERO:
                lines.append(line)

        for line in lines:
            loan.record_payment(
                line.installment_no, line.interest, line.principal, line.penalty, self.__paid_on
            )
        self.__lines = tuple(lines)

    def to_dict(self) -> dict:
        return {
            "payment_id": self.__payment_id,
            "loan_id": self.__loan_id,
            "amount": str(self.__amount),
            "paid_on": self.__paid_on.isoformat(),
            "teller_id": self.__teller_id,
            "lines": [line.to_dict() for line in self.__lines],
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Payment":
        return cls(
            payment_id=data["payment_id"],
            loan_id=data["loan_id"],
            amount=Decimal(data["amount"]),
            paid_on=date.fromisoformat(data["paid_on"]),
            teller_id=data["teller_id"],
            lines=tuple(AllocationLine.from_dict(d) for d in data["lines"]),
        )
