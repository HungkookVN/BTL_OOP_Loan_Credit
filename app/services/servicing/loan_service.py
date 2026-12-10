"""Service giải ngân và tra cứu khoản vay (UC05, UC06)."""

from datetime import date
from decimal import Decimal

from app.domain.common.employee import Employee
from app.domain.common.enums import LoanType
from app.domain.common.events import LOAN_DISBURSED, EventBus
from app.domain.common.exceptions import InvalidStateTransitionError
from app.domain.common.interfaces import IApprovedApplicationProvider
from app.domain.servicing.formatting import format_money
from app.domain.servicing.loan import Loan
from app.domain.servicing.loan_factory import LoanFactory
from app.domain.servicing.schedule import RepaymentSchedule
from app.repositories.base import IRepository
from app.services.servicing.service_utils import next_id, require_permission


class LoanService:
    """Điều phối giải ngân và xem lịch trả nợ.

    Phụ thuộc (tiêm qua constructor, lớp thật được nối ở main.py):
        provider: IApprovedApplicationProvider – nguồn hồ sơ đã duyệt của Phân hệ 1. Phân hệ 2
            chỉ biết interface và DTO ApprovedApplication, không biết lớp nào của Phân hệ 1.
        loan_repo: kho lưu khoản vay (IRepository chứa Loan).
        event_bus: nơi phát sự kiện LOAN_DISBURSED.
        factory: LoanFactory tạo sản phẩm và phương thức trả nợ theo loại vay.
    """

    def __init__(
        self,
        provider: IApprovedApplicationProvider,
        loan_repo: IRepository,
        event_bus: EventBus,
        factory: LoanFactory | None = None,
    ) -> None:
        self.__provider = provider
        self.__loan_repo = loan_repo
        self.__event_bus = event_bus
        self.__factory = factory or LoanFactory()

    def disburse(
        self,
        app_id: str,
        disbursed_on: date,
        manager: Employee,
        amount: Decimal | None = None,
    ) -> Loan:
        """UC05 – Giải ngân hồ sơ đã duyệt, sinh lịch trả nợ (UC06) và lưu khoản vay.

        BR05: chỉ giải ngân hồ sơ đã duyệt và chưa giải ngân; số tiền giải ngân không vượt số
        được duyệt; mỗi hồ sơ chỉ giải ngân 1 lần.

        Args:
            app_id: mã hồ sơ vay đã duyệt.
            disbursed_on: ngày giải ngân.
            manager: người ký giải ngân (phải có quyền "disburse").
            amount: số tiền giải ngân; bỏ trống thì giải ngân đúng số được duyệt.

        Raises:
            PermissionDeniedError: nhân viên không có quyền giải ngân.
            EntityNotFoundError: không có hồ sơ `app_id`.
            InvalidStateTransitionError: vi phạm BR05 hoặc kỳ hạn vượt mức tối đa của sản phẩm.
        """
        require_permission(manager, "disburse", "giải ngân")
        approved = self.__provider.get_approved(app_id)  # hồ sơ chưa duyệt / đã giải ngân → lỗi
        if self.find_by_app(app_id) is not None:
            # Phòng khi Phân hệ 1 chưa kịp đánh dấu: kho khoản vay đã có hồ sơ này thì chặn.
            raise InvalidStateTransitionError(f"Hồ sơ {app_id} đã được giải ngân trước đó")
        amount = approved.amount if amount is None else amount
        if not isinstance(amount, Decimal) or amount <= Decimal("0"):
            raise InvalidStateTransitionError(f"Số tiền giải ngân phải lớn hơn 0: {amount!r}")
        if amount > approved.amount:
            raise InvalidStateTransitionError(
                f"Số tiền giải ngân {format_money(amount)} vượt số được duyệt "
                f"{format_money(approved.amount)} của hồ sơ {app_id}"
            )
        product = self.__factory.create_product(approved.loan_type)
        if not product.is_term_allowed(approved.term_months):
            raise InvalidStateTransitionError(
                f"Kỳ hạn {approved.term_months} tháng vượt kỳ hạn tối đa "
                f"{product.max_term_months} tháng của sản phẩm {product.name}"
            )

        method = self.__factory.create_repayment_method(approved.loan_type)
        schedule = method.generate(amount, approved.annual_rate, approved.term_months, disbursed_on)
        loan = Loan(
            loan_id=next_id(self.__loan_repo, "KV"),
            app_id=approved.app_id,
            customer_id=approved.customer_id,
            loan_type=LoanType(approved.loan_type),
            principal=amount,
            annual_rate=approved.annual_rate,
            term_months=approved.term_months,
            disbursed_on=disbursed_on,
            schedule=schedule,
        )
        self.__loan_repo.save(loan)
        self.__provider.mark_disbursed(app_id)
        self.__event_bus.publish(
            LOAN_DISBURSED, {"loan_id": loan.loan_id, "app_id": app_id, "amount": amount}
        )
        return loan

    def get_schedule(self, loan_id: str, employee: Employee) -> RepaymentSchedule:
        """UC06 – Xem lịch trả nợ của khoản vay.

        Raises:
            PermissionDeniedError: nhân viên không có quyền xem lịch trả nợ.
            EntityNotFoundError: không có khoản vay `loan_id`.
        """
        require_permission(employee, "view_schedule", "xem lịch trả nợ")
        return self.find(loan_id).schedule

    def find(self, loan_id: str) -> Loan:
        """Lấy khoản vay theo mã.

        Raises:
            EntityNotFoundError: không có khoản vay `loan_id`.
        """
        return self.__loan_repo.find(loan_id)

    def find_by_app(self, app_id: str) -> Loan | None:
        """Khoản vay sinh ra từ hồ sơ `app_id`, hoặc None nếu chưa giải ngân."""
        return next((loan for loan in self.list_loans() if loan.app_id == app_id), None)

    def list_loans(self) -> list[Loan]:
        """Tất cả khoản vay, theo thứ tự mã."""
        return sorted(self.__loan_repo.find_all(), key=lambda loan: loan.loan_id)
