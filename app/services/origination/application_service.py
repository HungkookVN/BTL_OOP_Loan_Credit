"""UC02 – Lập hồ sơ vay, UC03 – Thẩm định. Cài đặt IApprovedApplicationProvider cho Phân hệ 2."""

from datetime import date
from decimal import Decimal

from app.domain.common.employee import Employee
from app.domain.common.enums import LoanType
from app.domain.common.exceptions import InvalidStateTransitionError
from app.domain.common.interfaces import ApprovedApplication, IApprovedApplicationProvider
from app.domain.origination.application import LoanApplication
from app.domain.origination.customer import IndividualCustomer
from app.repositories.base import IRepository
from app.services.origination.customer_service import CustomerService


class ApplicationService(IApprovedApplicationProvider):
    """Nghiệp vụ hồ sơ vay. Đồng thời là nơi để Phân hệ 2 lấy hồ sơ đã duyệt."""

    def __init__(self, application_repo: IRepository, customer_service: CustomerService) -> None:
        self.__applications = application_repo
        self.__customers = customer_service      

    def create_application(self, by: Employee, customer_id: str, amount: Decimal,
                           term_months: int, loan_type: LoanType,
                           collateral_ids: list[str], as_of: date) -> LoanApplication:
        by.require("create_application")
        customer=self.__customers.get_customer(customer_id)
        if isinstance(customer, IndividualCustomer):
            customer.check_age_eligible(as_of)
        collaterals=[]
        for id in collateral_ids:
            collaterals.append(self.__customers.get_collateral(id))
        app_id=self.__applications.next_id("HS")
        HS=LoanApplication(app_id,customer_id,amount, term_months,loan_type,collaterals,by.employee_id,as_of)
        self.__applications.save(HS)
        return HS

    def appraise(self, by: Employee, app_id: str, as_of: date) -> LoanApplication:
        by.require("appraise")
        app=self.get_application(app_id)
        app.appraise(as_of)
        self.__applications.save(app)
        return app

    def get_application(self, app_id: str) -> LoanApplication:
        return self.__applications.find(app_id)

    def list_by_status(self, status: str) -> list[LoanApplication]:
        result=[]
        for app in self.__applications.find_all():
            if app.status==status:
                result.append(app)
        return result

    def save(self, app: LoanApplication) -> None:
        """ApprovalService dùng để lưu hồ sơ sau khi duyệt/từ chối."""
        self.__applications.save(app)

    def get_approved(self, app_id: str) -> ApprovedApplication:
        app=self.get_application(app_id)
        if app.status!="approved":
            raise InvalidStateTransitionError(f"Hồ sơ {app_id} đang ở trạng thái '{app.status}', chưa thể giải ngân")
        return ApprovedApplication(app_id,customer_id=app.customer_id,amount=app.amount,term_months=app.term_months,
                                   loan_type=app.loan_type.value,annual_rate=app.annual_rate)

    def mark_disbursed(self, app_id: str) -> None:
        app=self.get_application(app_id)
        app.mark_disbursed()
        self.__applications.save(app)
