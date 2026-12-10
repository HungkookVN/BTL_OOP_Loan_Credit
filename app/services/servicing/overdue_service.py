"""Service xử lý quá hạn (UC08)."""

from datetime import date

from app.domain.common.employee import Employee
from app.domain.common.enums import LoanStatus
from app.domain.common.events import LOAN_OVERDUE, EventBus
from app.domain.servicing.loan import Loan
from app.repositories.base import IRepository
from app.services.servicing.service_utils import require_permission


class OverdueService:
    """Quét các khoản vay để phát hiện quá hạn và nợ xấu.

    Phụ thuộc (tiêm qua constructor):
        loan_repo: kho lưu khoản vay (Loan).
        event_bus: nơi phát sự kiện LOAN_OVERDUE.
    """

    def __init__(self, loan_repo: IRepository, event_bus: EventBus) -> None:
        self.__loan_repo = loan_repo
        self.__event_bus = event_bus

    def scan(self, as_of: date, teller: Employee) -> list[Loan]:
        """UC08 – Quét quá hạn tại ngày `as_of`.

        BR07: phân loại lại mọi khoản vay chưa tất toán (Loan.classify): có kỳ quá hạn thì
        OVERDUE, quá hạn hơn bad_debt_days ngày thì BAD_DEBT. Lưu lại khoản vay đổi trạng thái
        và phát LOAN_OVERDUE cho mỗi khoản đang quá hạn.

        Returns:
            Các khoản vay đang quá hạn hoặc nợ xấu, quá hạn lâu nhất trước.

        Raises:
            PermissionDeniedError: nhân viên không có quyền xử lý quá hạn.
        """
        require_permission(teller, "process_overdue", "xử lý quá hạn")
        overdue: list[Loan] = []
        for loan in self.__loan_repo.find_all():
            if loan.is_settled():
                continue
            before = loan.status
            after = loan.classify(as_of)
            if after != before:
                self.__loan_repo.save(loan)
            if after in (LoanStatus.OVERDUE, LoanStatus.BAD_DEBT):
                days = loan.days_overdue(as_of)
                overdue.append(loan)
                self.__event_bus.publish(
                    LOAN_OVERDUE, {"loan_id": loan.loan_id, "days_overdue": days}
                )
        return sorted(overdue, key=lambda loan: loan.days_overdue(as_of), reverse=True)
