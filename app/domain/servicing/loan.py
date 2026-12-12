"""Khoản vay đã giải ngân (Phân hệ 2 – Giải ngân & Thu nợ)."""

from datetime import date
from decimal import Decimal

from app.config import get_int
from app.domain.common.enums import LoanStatus, LoanType
from app.domain.common.exceptions import (
    InvalidPaymentError,
    InvalidStateTransitionError,
    LoanNotSettleableError,
)
from app.domain.servicing.formatting import format_money
from app.domain.servicing.penalty import PenaltyCharge
from app.domain.servicing.schedule import RepaymentSchedule
from app.domain.servicing.validation import check_id as _check_id
from app.repositories.base import ISerializable

_ZERO = Decimal("0")


class Loan(ISerializable):
    """Khoản vay đã giải ngân.

    Quan hệ hợp thành: Loan ◆— RepaymentSchedule ◆— Installment. Lịch trả nợ thuộc về khoản vay.
    Thực thi ISerializable để lưu được qua IRepository (entity_id chính là loan_id).

    Thuộc tính:
        loan_id: mã khoản vay, dạng KVxxxx.
        app_id: mã hồ sơ vay gốc đã được duyệt, dạng HSxxxx.
        customer_id: mã khách hàng đứng tên khoản vay, dạng KHxxxx.
        loan_type: loại vay (LoanType).
        principal: gốc giải ngân (VND), không đổi sau khi giải ngân.
        annual_rate: lãi suất năm thực tế của khoản vay, lấy từ hồ sơ đã duyệt.
        term_months: kỳ hạn vay (tháng), bằng số kỳ của lịch trả nợ.
        disbursed_on: ngày giải ngân.
        schedule: lịch trả nợ của khoản vay.
        status: trạng thái (ACTIVE / OVERDUE / BAD_DEBT / SETTLED); không có setter, chỉ đổi qua
            classify() và settle().
        outstanding_principal: dư nợ gốc còn lại, tính từ số gốc đã trả trong lịch.
    """

    def __init__(
        self,
        loan_id: str,
        app_id: str,
        customer_id: str,
        loan_type: LoanType,
        principal: Decimal,
        annual_rate: Decimal,
        term_months: int,
        disbursed_on: date,
        schedule: RepaymentSchedule,
        status: LoanStatus = LoanStatus.ACTIVE,
    ) -> None:
        self.__loan_id = _check_id(loan_id, "KV", "Mã khoản vay")
        self.__app_id = _check_id(app_id, "HS", "Mã hồ sơ vay")
        self.__customer_id = _check_id(customer_id, "KH", "Mã khách hàng")
        if not isinstance(loan_type, LoanType):
            raise ValueError(f"Loại vay phải là LoanType, nhận được {loan_type!r}")
        if not isinstance(principal, Decimal) or principal <= _ZERO:
            raise ValueError(f"Gốc giải ngân phải là Decimal dương, nhận được {principal!r}")
        if not isinstance(annual_rate, Decimal) or annual_rate < _ZERO:
            raise ValueError(f"Lãi suất năm phải là Decimal không âm, nhận được {annual_rate!r}")
        if not isinstance(term_months, int) or isinstance(term_months, bool) or term_months < 1:
            raise ValueError(f"Kỳ hạn phải là số nguyên từ 1 tháng, nhận được {term_months!r}")
        if not isinstance(disbursed_on, date):
            raise ValueError(f"Ngày giải ngân phải là kiểu date, nhận được {disbursed_on!r}")
        if not isinstance(schedule, RepaymentSchedule):
            raise ValueError("Lịch trả nợ phải là RepaymentSchedule")
        if schedule.term != term_months:
            raise ValueError(f"Lịch có {schedule.term} kỳ nhưng kỳ hạn vay là {term_months} tháng")
        if schedule.total_principal != principal:
            raise ValueError(
                f"Tổng gốc của lịch {format_money(schedule.total_principal)} "
                f"khác gốc giải ngân {format_money(principal)}"
            )
        if not isinstance(status, LoanStatus):
            raise ValueError(f"Trạng thái phải là LoanStatus, nhận được {status!r}")
        self.__loan_type = loan_type
        self.__principal = principal
        self.__annual_rate = annual_rate
        self.__term_months = term_months
        self.__disbursed_on = disbursed_on
        self.__schedule = schedule
        self.__status = status

    @property
    def loan_id(self) -> str:
        return self.__loan_id

    @property
    def entity_id(self) -> str:
        """Mã định danh theo hợp đồng ISerializable – chính là mã khoản vay."""
        return self.__loan_id

    @property
    def app_id(self) -> str:
        return self.__app_id

    @property
    def customer_id(self) -> str:
        return self.__customer_id

    @property
    def loan_type(self) -> LoanType:
        return self.__loan_type

    @property
    def principal(self) -> Decimal:
        return self.__principal

    @property
    def annual_rate(self) -> Decimal:
        return self.__annual_rate

    @property
    def term_months(self) -> int:
        return self.__term_months

    @property
    def disbursed_on(self) -> date:
        return self.__disbursed_on

    @property
    def schedule(self) -> RepaymentSchedule:
        return self.__schedule

    @property
    def status(self) -> LoanStatus:
        return self.__status

    @property
    def outstanding_principal(self) -> Decimal:
        """Dư nợ gốc còn lại."""
        paid = sum((i.paid_principal for i in self.__schedule.installments), _ZERO)
        return self.__principal - paid

    @property
    def outstanding_interest(self) -> Decimal:
        """Tổng lãi theo lịch mà khách còn phải trả (chưa tính tiền phạt)."""
        return sum((i.remaining_interest for i in self.__schedule.installments), _ZERO)

    def is_settled(self) -> bool:
        """Khoản vay đã tất toán chưa."""
        return self.__status == LoanStatus.SETTLED

    def penalty_charges(self, as_of: date) -> list[PenaltyCharge]:
        """BR07 – Các khoản phạt quá hạn còn phải trả tại ngày `as_of`, kỳ cũ trước."""
        charges = (i.penalty(as_of, self.__annual_rate) for i in self.__schedule.installments)
        return [c for c in charges if c.amount > _ZERO]

    def outstanding_penalty(self, as_of: date) -> Decimal:
        """Tổng tiền phạt quá hạn còn phải trả tại ngày `as_of`."""
        return sum((c.amount for c in self.penalty_charges(as_of)), _ZERO)

    def total_outstanding(self, as_of: date) -> Decimal:
        """Tổng số tiền khách còn phải trả để tất toán tại `as_of`: gốc + lãi + phạt."""
        return (
            self.outstanding_principal + self.outstanding_interest + self.outstanding_penalty(as_of)
        )

    def record_payment(
        self,
        installment_no: int,
        interest: Decimal,
        principal: Decimal,
        penalty: Decimal = _ZERO,
        as_of: date | None = None,
    ) -> None:
        """UC07 – Ghi nhận số phạt, lãi và gốc đã trả cho một kỳ.

        Việc chia tiền thu cho từng kỳ theo thứ tự phạt → lãi → gốc (BR06) do Payment.allocate()
        quyết định; hàm này chỉ ghi số đã chia vào đúng kỳ. Kiểm tra hết trước rồi mới ghi, để
        lỗi không làm kỳ bị ghi dở.

        Args:
            penalty: tiền phạt trả cho kỳ; khác 0 thì phải có `as_of` để biết phạt còn bao nhiêu.
            as_of: ngày thanh toán, dùng để tính phạt còn phải trả.

        Raises:
            InvalidStateTransitionError: khoản vay đã tất toán (BR08).
            EntityNotFoundError: không có kỳ mang số `installment_no`.
            InvalidPaymentError: số tiền không hợp lệ hoặc vượt số còn phải trả của kỳ.
        """
        if self.is_settled():
            raise InvalidStateTransitionError(
                f"Khoản vay {self.__loan_id} đã tất toán, không nhận thanh toán nữa"
            )
        installment = self.__schedule.get_installment(installment_no)
        if not isinstance(penalty, Decimal) or penalty < _ZERO:
            raise InvalidPaymentError(f"Số tiền trả phạt không hợp lệ: {penalty!r}")
        if penalty > _ZERO and not isinstance(as_of, date):
            raise ValueError("Trả tiền phạt thì phải có ngày thanh toán as_of")
        penalty_left = installment.penalty(as_of, self.__annual_rate).amount if as_of else _ZERO
        for label, amount, remaining in (
            ("phạt", penalty, penalty_left),
            ("lãi", interest, installment.remaining_interest),
            ("gốc", principal, installment.remaining_principal),
        ):
            if not isinstance(amount, Decimal) or amount < _ZERO:
                raise InvalidPaymentError(f"Số tiền trả {label} không hợp lệ: {amount!r}")
            if amount > remaining:
                raise InvalidPaymentError(
                    f"Số tiền trả {label} {format_money(amount)} vượt số {label} còn phải trả "
                    f"{format_money(remaining)} của kỳ {installment_no}"
                )
        if penalty == _ZERO and interest == _ZERO and principal == _ZERO:
            raise InvalidPaymentError("Số tiền trả phải lớn hơn 0")
        if penalty > _ZERO:
            installment.pay_penalty(penalty)
        if interest > _ZERO:
            installment.pay_interest(interest)
        if principal > _ZERO:
            installment.pay_principal(principal)

    def days_overdue(self, as_of: date) -> int:
        """Số ngày quá hạn lâu nhất tại ngày `as_of`: tính từ ngày đến hạn của kỳ chưa trả đủ
        cũ nhất. Trả 0 nếu không có kỳ nào quá hạn."""
        overdue = [i for i in self.__schedule.installments if i.is_overdue(as_of)]
        return max(((as_of - i.due_date).days for i in overdue), default=0)

    def classify(self, as_of: date) -> LoanStatus:
        """BR07 – Phân loại khoản vay tại ngày `as_of` và cập nhật trạng thái.

        Không có kỳ quá hạn: ACTIVE. Quá hạn không quá bad_debt_days ngày (config): OVERDUE.
        Quá hạn lâu hơn: BAD_DEBT (Nợ xấu). Khoản vay đã tất toán thì giữ nguyên SETTLED.
        """
        if self.is_settled():
            return self.__status
        days = self.days_overdue(as_of)
        if days > get_int("servicing", "bad_debt_days"):
            self.__status = LoanStatus.BAD_DEBT
        elif days > 0:
            self.__status = LoanStatus.OVERDUE
        else:
            self.__status = LoanStatus.ACTIVE
        return self.__status

    def settle(self, outstanding_penalty: Decimal = _ZERO) -> None:
        """BR08 – Tất toán: chỉ khi gốc + lãi + phạt còn lại đều bằng 0.

        Args:
            outstanding_penalty: tiền phạt quá hạn còn nợ tại thời điểm tất toán. Lớp Loan không
                tự tính phạt (phạt phụ thuộc ngày và lãi suất), nên nơi gọi truyền vào.

        Raises:
            InvalidStateTransitionError: khoản vay đã tất toán rồi.
            LoanNotSettleableError: còn gốc, lãi hoặc phạt chưa trả.
        """
        if not isinstance(outstanding_penalty, Decimal) or outstanding_penalty < _ZERO:
            raise ValueError(f"Tiền phạt còn nợ phải là Decimal không âm: {outstanding_penalty!r}")
        if self.is_settled():
            raise InvalidStateTransitionError(f"Khoản vay {self.__loan_id} đã tất toán rồi")
        principal_left = self.outstanding_principal
        interest_left = self.outstanding_interest
        if principal_left > _ZERO or interest_left > _ZERO or outstanding_penalty > _ZERO:
            raise LoanNotSettleableError(
                f"Khoản vay {self.__loan_id} chưa thể tất toán: còn gốc "
                f"{format_money(principal_left)}, lãi {format_money(interest_left)}, "
                f"phạt {format_money(outstanding_penalty)}"
            )
        self.__status = LoanStatus.SETTLED

    def to_dict(self) -> dict:
        """Lịch trả nợ không có mã riêng và thuộc về khoản vay (quan hệ hợp thành) nên được lưu
        lồng trong khoản vay, khác với các đối tượng độc lập vốn chỉ tham chiếu bằng mã."""
        return {
            "loan_id": self.__loan_id,
            "app_id": self.__app_id,
            "customer_id": self.__customer_id,
            "loan_type": self.__loan_type.value,
            "principal": str(self.__principal),
            "annual_rate": str(self.__annual_rate),
            "term_months": self.__term_months,
            "disbursed_on": self.__disbursed_on.isoformat(),
            "status": self.__status.value,
            "schedule": self.__schedule.to_dict(),
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Loan":
        return cls(
            loan_id=data["loan_id"],
            app_id=data["app_id"],
            customer_id=data["customer_id"],
            loan_type=LoanType(data["loan_type"]),
            principal=Decimal(data["principal"]),
            annual_rate=Decimal(data["annual_rate"]),
            term_months=data["term_months"],
            disbursed_on=date.fromisoformat(data["disbursed_on"]),
            schedule=RepaymentSchedule.from_dict(data["schedule"]),
            status=LoanStatus(data["status"]),
        )
