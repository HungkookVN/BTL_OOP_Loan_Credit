"""UC04 – Duyệt / từ chối hồ sơ vay (BR03, BR04)."""

from datetime import date

from app.config import get_decimal
from app.domain.common.employee import Employee
from app.domain.common.events import EventBus, APPLICATION_APPROVED, APPLICATION_REJECTED
from app.domain.common.exceptions import CreditRejectedError, DebtRatioExceededError
from app.domain.origination.application import LoanApplication
from app.domain.origination.scoring import ICreditScorer
from app.services.origination.application_service import ApplicationService
from app.services.origination.customer_service import CustomerService


class ApprovalService:
    """Quản lý duyệt hoặc từ chối hồ sơ. Cách chấm điểm được truyền vào (Strategy)."""

    def __init__(self, application_service: ApplicationService,
                 customer_service: CustomerService,
                 scorer: ICreditScorer, event_bus: EventBus) -> None:
        self.__applications = application_service
        self.__customer_service = customer_service
        self.__scorer = scorer
        self.__event_bus = event_bus

    def approve(self, by: Employee, app_id: str, as_of: date) -> LoanApplication:
        by.require("approve")
        app = self.__applications.get_application(app_id)
        customer = self.__customer_service.get_customer(app.customer_id)
        score = self.__scorer.score(customer, app.amount, list(app.collaterals), as_of)

        dti = app.dti(customer)
        max_dti = get_decimal("origination", "max_dti")

        if score.is_rejected():
            reason = f"Điểm tín dụng {score.score} – hạng {score.grade}"
            self.__reject_and_save(app, by.employee_id, reason)
            raise CreditRejectedError(reason)

        elif dti > max_dti:
            reason = f"Tỷ lệ nợ/thu nhập {dti:.2f} vượt ngưỡng {max_dti}"
            self.__reject_and_save(app, by.employee_id, reason)
            raise DebtRatioExceededError(reason)

        else:
            app.approve(by.employee_id, score)
            self.__applications.save(app)
            self.__event_bus.publish(APPLICATION_APPROVED, {
                "app_id": app.app_id,
                "customer_id": app.customer_id,
                "decided_by": by.employee_id,
                "score": score.score,
                "grade": score.grade,
            })
            return app

    def reject(self, by: Employee, app_id: str, reason: str) -> LoanApplication:
        by.require("reject")
        app = self.__applications.get_application(app_id)
        self.__reject_and_save(app, by.employee_id, reason)
        return app

    def __reject_and_save(self, app: LoanApplication, by_id: str, reason: str) -> None:
        """Từ chối → lưu → báo sự kiện. Dùng cho BR03, BR04 và từ chối thủ công."""
        app.reject(by_id, reason)
        self.__applications.save(app)
        self.__event_bus.publish(APPLICATION_REJECTED, {
            "app_id": app.app_id,
            "customer_id": app.customer_id,
            "decided_by": by_id,
            "reason": reason,
        })
