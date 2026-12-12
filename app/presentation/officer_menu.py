"""Menu cán bộ tín dụng: UC01 khách hàng & tài sản, UC02 lập hồ sơ, UC03 thẩm định."""

from datetime import date

from app.domain.common.employee import Employee
from app.domain.common.enums import LoanType
from app.presentation.base_menu import BaseMenu
from app.services.origination.application_service import ApplicationService
from app.services.origination.customer_service import CustomerService


class OfficerMenu(BaseMenu):
    def __init__(self, user: Employee, customer_svc: CustomerService, app_svc: ApplicationService) -> None:
        super().__init__(user)
        self.__customers = customer_svc
        self.__apps = app_svc

    def _title(self) -> str:
        return "MENU CÁN BỘ TÍN DỤNG"

    def _options(self):
        return [
            ("Đăng ký khách hàng cá nhân", self._register_individual),
            ("Đăng ký khách hàng doanh nghiệp", self._register_corporate),
            ("Thêm tài sản đảm bảo", self._add_collateral),
            ("Xem khách hàng và tài sản", self._view_customer),
            ("Lập hồ sơ vay", self._create_application),
            ("Thẩm định hồ sơ", self._appraise),
            ("Xem danh sách hồ sơ", self._list_applications),
        ]

    # ---------- UC01 ----------
    def _register_individual(self) -> None:                      
        print("--- Đăng ký khách hàng cá nhân ---")
        c = self.__customers.register_individual(
            self._user,
            self._ask_str("Họ tên: "),
            self._ask_str("Số điện thoại: "),
            self._ask_decimal("Thu nhập/tháng: "),
            self._ask_decimal("Nợ đang trả/tháng: ", allow_zero=True),
            self._ask_str("CCCD (12 số): "),
            self._ask_date("Ngày sinh"),
            self._ask_str("Nghề nghiệp: "),
            date.today(),
        )
        print(f"Đã đăng ký khách {c.customer_id} – {c.full_name}")

    def _register_corporate(self) -> None:
        print("---Đăng ký khách hàng doanh nghiệp---")
        c = self.__customers.register_corporate(
            self._user,
            self._ask_str("Tên doanh nghiệp: "),               
            self._ask_str("Số điện thoại: "),
            self._ask_decimal("Lợi nhuận ròng/tháng: "),       
            self._ask_decimal("Nợ đang trả/tháng: ", allow_zero=True),
            self._ask_str("Mã số thuế (10 hoặc 13 số): "),
            self._ask_str("Người đại diện: "),                 
            self._ask_decimal("Doanh thu năm: "),
        )
        print(f"Đã đăng ký doanh nghiệp {c.customer_id} – {c.full_name}")

    def _add_collateral(self) -> None:                             
        print("--- Thêm tài sản đảm bảo ---")
        owner = self._ask_str("Mã khách hàng (KH...): ")
        kind = self._ask_choice("Loại tài sản: ", ["Nhà đất", "Xe", "Sổ tiết kiệm"])
        value = self._ask_decimal("Giá trị thị trường: ")
        if kind == 0:
            ts = self.__customers.add_real_estate(
                self._user, owner, value, self._ask_str("Số sổ đỏ: "),
                float(self._ask_decimal("Diện tích (m2): ")), self._ask_str("Địa chỉ: "))
        elif kind == 1:
            ts = self.__customers.add_vehicle(
                self._user, owner, value, self._ask_str("Biển số: "),
                self._ask_int("Năm sản xuất: ", 1900, date.today().year))
        else:
            ts = self.__customers.add_savings_deposit(
                self._user, owner, value, self._ask_str("Số sổ: "),
                self._ask_int("Kỳ hạn sổ (tháng): ", 1, 360))
        print(f"Đã thêm tài sản {ts.collateral_id} cho {owner}")

    def _view_customer(self) -> None:
        print("--- Xem khách hàng và tài sản ---")
        customer_id = self._ask_str("Mã khách hàng (KH...): ")
        c = self.__customers.get_customer(customer_id)
        print(f"Mã KH        : {c.customer_id}")
        print(f"Tên          : {c.full_name}")
        print(f"Điện thoại   : {c.phone}")
        print(f"Thu nhập/tháng: {c.monthly_income}")
        print(f"Nợ/tháng     : {c.existing_debt}")
        print(f"Giấy tờ      : {c.get_id_document()}")
        collaterals = self.__customers.collaterals_of(customer_id)
        if not collaterals:
            print("Khách chưa có tài sản đảm bảo.")
            return
        print("Tài sản đảm bảo:")
        for ts in collaterals:
            print(f"  {ts.collateral_id} | {type(ts).__name__} | {ts.market_value}")

    # ---------- UC02 ----------
    def _create_application(self) -> None:
        print("--- Lập hồ sơ vay ---")
        customer_id = self._ask_str("Mã khách hàng (KH...): ")
        amount = self._ask_decimal("Số tiền vay: ")
        term = self._ask_int("Kỳ hạn (tháng): ", 1, 360)
        kind = self._ask_choice("Loại vay: ", ["Tiêu dùng", "Thế chấp"])
        loan_type = LoanType.CONSUMER if kind == 0 else LoanType.MORTGAGE
        s = input("Mã tài sản (cách nhau dấu phẩy, bỏ trống nếu không có): ")
        ids = [x.strip() for x in s.split(",") if x.strip()]
        app = self.__apps.create_application(
            self._user, customer_id, amount, term, loan_type, ids, date.today()
        )
        print(f"Đã lập hồ sơ {app.app_id} – {app.status} – trả kỳ đầu {app.monthly_payment()}")

    # ---------- UC03 ----------
    def _appraise(self) -> None:                                   # MẪU
        app = self.__apps.appraise(self._user, self._ask_str("Mã hồ sơ (HS...): "), date.today())
        print(f"Hồ sơ {app.app_id} → {app.status} | hạn mức tài sản {app.max_loanable(date.today())}")

    def _list_applications(self) -> None:
        statuses = ["new", "under_review", "approved", "rejected", "disbursed"]
        status = statuses[self._ask_choice("Trạng thái: ", statuses)]
        apps = self.__apps.list_by_status(status)
        if not apps:
            print("Không có hồ sơ.")
            return
        for app in apps:
            print(f"{app.app_id} | {app.customer_id} | {app.amount} | "
                  f"{app.term_months} tháng | {app.loan_type.value}")
