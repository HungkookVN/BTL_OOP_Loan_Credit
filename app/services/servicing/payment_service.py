"""Service thu nợ và tất toán (UC07, UC08)."""

from datetime import date
from decimal import Decimal

from app.domain.common.employee import Employee
from app.domain.common.events import LOAN_SETTLED, PAYMENT_RECEIVED, EventBus
from app.domain.servicing.loan import Loan
from app.domain.servicing.payment import Payment
from app.domain.servicing.penalty import PenaltyCharge
from app.repositories.base import IRepository
from app.services.servicing.service_utils import next_id, require_permission


class PaymentService:
    """Điều phối thu nợ hàng tháng và tất toán khoản vay.

    Phụ thuộc (tiêm qua constructor):
        loan_repo: kho lưu khoản vay (Loan).
        payment_repo: kho lưu giao dịch thu nợ (Payment).
        event_bus: nơi phát sự kiện PAYMENT_RECEIVED và LOAN_SETTLED.

    Dùng PenaltyCharge (quan hệ phụ thuộc) để báo khoản phạt và tính số tiền cần trả.
    """

    def __init__(
        self, loan_repo: IRepository, payment_repo: IRepository, event_bus: EventBus
    ) -> None:
        self.__loan_repo = loan_repo
        self.__payment_repo = payment_repo
        self.__event_bus = event_bus

    def collect(self, loan_id: str, amount: Decimal, as_of: date, teller: Employee) -> Payment:
        """UC07 – Thu nợ hàng tháng.

        Tạo giao dịch, phân bổ theo BR06 (Payment.allocate), phân loại lại khoản vay theo BR07,
        rồi lưu khoản vay và giao dịch.

        Raises:
            PermissionDeniedError: nhân viên không có quyền thu nợ.
            EntityNotFoundError: không có khoản vay `loan_id`.
            InvalidStateTransitionError: khoản vay đã tất toán (BR08).
            InvalidPaymentError: số tiền không dương hoặc vượt tổng nợ còn lại (BR06).
        """
        require_permission(teller, "collect_payment", "thu nợ")
        loan: Loan = self.__loan_repo.find(loan_id)
        payment = Payment(
            payment_id=next_id(self.__payment_repo, "GD"),
            loan_id=loan.loan_id,
            amount=amount,
            paid_on=as_of,
            teller_id=teller.employee_id,
        )
        payment.allocate(loan)
        loan.classify(as_of)
        self.__loan_repo.save(loan)
        self.__payment_repo.save(payment)
        self.__event_bus.publish(
            PAYMENT_RECEIVED,
            {"loan_id": loan.loan_id, "payment_id": payment.payment_id, "amount": amount},
        )
        return payment

    def settle(self, loan_id: str, as_of: date, teller: Employee) -> Loan:
        """UC08 – Tất toán khoản vay.

        BR08: chỉ tất toán khi gốc + lãi + phạt còn lại (phạt tính tại `as_of`) đều bằng 0.

        Raises:
            PermissionDeniedError: nhân viên không có quyền tất toán.
            EntityNotFoundError: không có khoản vay `loan_id`.
            InvalidStateTransitionError: khoản vay đã tất toán rồi.
            LoanNotSettleableError: còn gốc, lãi hoặc phạt chưa trả.
        """
        require_permission(teller, "settle", "tất toán")
        loan: Loan = self.__loan_repo.find(loan_id)
        loan.settle(loan.outstanding_penalty(as_of))
        self.__loan_repo.save(loan)
        self.__event_bus.publish(LOAN_SETTLED, {"loan_id": loan.loan_id})
        return loan

    def get_penalties(self, loan_id: str, as_of: date) -> list[PenaltyCharge]:
        """BR07 – Các khoản phạt quá hạn còn phải trả của khoản vay tại `as_of`."""
        return self.__loan_repo.find(loan_id).penalty_charges(as_of)

    def get_payoff_amount(self, loan_id: str, as_of: date) -> Decimal:
        """Số tiền cần nộp tại `as_of` để trả hết nợ (gốc + lãi theo lịch + phạt)."""
        return self.__loan_repo.find(loan_id).total_outstanding(as_of)

    def list_payments(self, loan_id: str) -> list[Payment]:
        """Các giao dịch đã thu của khoản vay, theo thứ tự mã giao dịch."""
        payments = [p for p in self.__payment_repo.find_all() if p.loan_id == loan_id]
        return sorted(payments, key=lambda p: p.payment_id)
