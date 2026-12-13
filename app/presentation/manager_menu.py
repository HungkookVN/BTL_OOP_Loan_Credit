"""Menu trưởng phòng: UC04 duyệt / từ chối, UC05 giải ngân (gọi Phân hệ 2)."""

from datetime import date
from decimal import Decimal, InvalidOperation

from app.domain.common.employee import Employee
from app.presentation.base_menu import BaseMenu
from app.services.origination.application_service import ApplicationService
from app.services.origination.approval_service import ApprovalService
from app.services.servicing.loan_service import LoanService


class ManagerMenu(BaseMenu):
    def __init__(self, user: Employee, approval_svc: ApprovalService,
                 app_svc: ApplicationService, loan_svc: LoanService) -> None:
        super().__init__(user)
        self.__approval = approval_svc
        self.__apps = app_svc
        self.__loans = loan_svc

    def _title(self) -> str:
        return "MENU TRƯỞNG PHÒNG TÍN DỤNG"

    def _options(self):
        return [
            ("Xem hồ sơ chờ duyệt", self._list_pending),
            ("Duyệt hồ sơ", self._approve),
            ("Từ chối hồ sơ", self._reject),
            ("Xem hồ sơ đã duyệt (chờ giải ngân)", self._list_approved),
            ("Giải ngân", self._disburse),
        ]

 
    def _print_app(self, app) -> None:                        
        print(f"{app.app_id} | KH {app.customer_id} | {app.amount} đ | {app.term_months} tháng | "
              f"{app.loan_type.value} | trả kỳ đầu {app.monthly_payment()}")

    # ---------- UC04 ----------
    def _list_pending(self) -> None:
        apps = self.__apps.list_by_status("under_review")
        if not apps:
            print("Không có hồ sơ chờ duyệt.")
            return
        for app in apps:
            self._print_app(app)

    def _approve(self) -> None:                               
        app = self.__approval.approve(self._user, self._ask_str("Mã hồ sơ (HS...): "), date.today())
        print(f"Đã duyệt {app.app_id} – điểm {app.credit_score.score}, hạng {app.credit_score.grade}")

    def _reject(self) -> None:
        app_id = self._ask_str("Mã hồ sơ (HS...): ")
        reason = self._ask_str("Lý do từ chối: ")
        app = self.__approval.reject(self._user, app_id, reason)
        print(f"Đã từ chối {app.app_id} – lý do: {app.decision_note}")

    # ---------- UC05 ----------
    def _list_approved(self) -> None:
        apps = self.__apps.list_by_status("approved")
        if not apps:
            print("Không có hồ sơ chờ giải ngân.")
            return
        for app in apps:
            self._print_app(app)

    def _disburse(self) -> None:
        app_id = self._ask_str("Mã hồ sơ (HS...): ")
        s = input("Số tiền giải ngân (bỏ trống = giải ngân đủ số được duyệt): ").strip()
        amount = None
        if s:
            try:
                amount = Decimal(s.replace(".", "").replace(",", ""))
            except InvalidOperation:
                print("Số tiền không hợp lệ.")
                return
        loan = self.__loans.disburse(app_id, date.today(), self._user, amount)
        schedule = loan.schedule
        print(f"Đã giải ngân {loan.principal} đ cho hồ sơ {loan.app_id} → khoản vay {loan.loan_id}")
        print(f"Lịch trả nợ ({schedule.method_name}): {schedule.term} kỳ, "
              f"tổng phải trả {schedule.total_payable}")
        for ins in schedule.installments[:3]:
            print(f"  Kỳ {ins.no} | {ins.due_date} | gốc {ins.principal} | lãi {ins.interest}")
        if schedule.term > 3:
            print("  ...")
