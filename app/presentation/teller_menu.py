"""Menu Giao dịch viên – giao diện console của Phân hệ 2 (UC06, UC07, UC08)."""

from datetime import date
from decimal import Decimal, InvalidOperation

from app.domain.common.employee import Employee
from app.domain.common.enums import InstallmentStatus, LoanStatus
from app.domain.common.exceptions import LoanSystemError
from app.domain.servicing.formatting import format_money
from app.services.servicing.loan_service import LoanService
from app.services.servicing.overdue_service import OverdueService
from app.services.servicing.payment_service import PaymentService

_LOAN_STATUS_LABELS = {
    LoanStatus.ACTIVE: "Đang vay",
    LoanStatus.OVERDUE: "Quá hạn",
    LoanStatus.BAD_DEBT: "Nợ xấu",
    LoanStatus.SETTLED: "Đã tất toán",
}

_INSTALLMENT_STATUS_LABELS = {
    InstallmentStatus.UNPAID: "Chưa trả",
    InstallmentStatus.PARTIAL: "Trả một phần",
    InstallmentStatus.PAID: "Đã trả",
}

_METHOD_LABELS = {
    "annuity": "Trả góp đều",
    "equal_principal": "Gốc đều",
    "bullet": "Trả lãi hàng tháng, gốc cuối kỳ",
}


class TellerMenu:
    """Menu dành cho Giao dịch viên.

    Chỉ nhập/xuất và gọi service; mọi tính toán và quy tắc nghiệp vụ nằm ở tầng service/domain.
    Lỗi nghiệp vụ (LoanSystemError) và lỗi nhập sai định dạng (ValueError) được bắt tại đây.

    Thuộc tính:
        teller: nhân viên đang đăng nhập (vai trò TELLER).
        loan_service: tra cứu khoản vay, xem lịch trả nợ (UC06).
        payment_service: thu nợ (UC07), tất toán (UC08).
        overdue_service: quét quá hạn (UC08).
    """

    def __init__(
        self,
        teller: Employee,
        loan_service: LoanService,
        payment_service: PaymentService,
        overdue_service: OverdueService,
    ) -> None:
        self.__teller = teller
        self.__loans = loan_service
        self.__payments = payment_service
        self.__overdue = overdue_service
        self.__actions = {
            "1": ("Danh sách khoản vay", self.__list_loans),
            "2": ("Xem lịch trả nợ (UC06)", self.__view_schedule),
            "3": ("Thu nợ (UC07)", self.__collect),
            "4": ("Quét quá hạn (UC08)", self.__scan_overdue),
            "5": ("Tất toán khoản vay (UC08)", self.__settle),
            "6": ("Lịch sử giao dịch của khoản vay", self.__payment_history),
        }

    def run(self) -> None:
        """Vòng lặp menu cho tới khi người dùng chọn đăng xuất."""
        while True:
            print(f"\n===== MENU GIAO DỊCH VIÊN – {self.__teller.full_name} =====")
            for key, (label, _) in self.__actions.items():
                print(f"  {key}. {label}")
            print("  0. Đăng xuất")
            choice = input("Chọn: ").strip()
            if choice == "0":
                return
            action = self.__actions.get(choice)
            if action is None:
                print("Lựa chọn không hợp lệ.")
                continue
            try:
                action[1]()
            except LoanSystemError as e:
                print(f"Lỗi: {e}")
            except ValueError as e:
                print(f"Dữ liệu nhập không hợp lệ: {e}")

    # ===== Các chức năng =====

    def __list_loans(self) -> None:
        loans = self.__loans.list_loans()
        if not loans:
            print("Chưa có khoản vay nào.")
            return
        print(
            f"{'Mã KV':<8}{'Hồ sơ':<8}{'Khách':<8}"
            f"{'Gốc giải ngân':>16}{'Dư nợ gốc':>16}  Trạng thái"
        )
        for loan in loans:
            print(
                f"{loan.loan_id:<8}{loan.app_id:<8}{loan.customer_id:<8}"
                f"{format_money(loan.principal):>16}{format_money(loan.outstanding_principal):>16}"
                f"  {_LOAN_STATUS_LABELS[loan.status]}"
            )

    def __view_schedule(self) -> None:
        """UC06 – Xem lịch trả nợ."""
        loan_id = self.__read_loan_id()
        schedule = self.__loans.get_schedule(loan_id, self.__teller)
        method = _METHOD_LABELS.get(schedule.method_name, schedule.method_name)
        print(f"\nLịch trả nợ {loan_id} – {method}, {schedule.term} kỳ")
        print(f"{'Kỳ':>4}  {'Đến hạn':<12}{'Gốc':>14}{'Lãi':>14}{'Tổng':>14}  Trạng thái")
        for ins in schedule.installments:
            print(
                f"{ins.no:>4}  {ins.due_date.strftime('%d/%m/%Y'):<12}"
                f"{format_money(ins.principal):>14}{format_money(ins.interest):>14}"
                f"{format_money(ins.total_due):>14}  {_INSTALLMENT_STATUS_LABELS[ins.status]}"
            )
        print(
            f"Tổng gốc {format_money(schedule.total_principal)} | "
            f"tổng lãi {format_money(schedule.total_interest)} | "
            f"tổng phải trả {format_money(schedule.total_payable)}"
        )

    def __collect(self) -> None:
        """UC07 – Thu nợ hàng tháng."""
        loan_id = self.__read_loan_id()
        as_of = self.__read_date("Ngày nộp tiền")
        self.__show_debt(loan_id, as_of)
        amount = self.__read_money("Số tiền khách nộp")
        payment = self.__payments.collect(loan_id, amount, as_of, self.__teller)
        print(f"Đã thu {format_money(payment.amount)} – mã giao dịch {payment.payment_id}")
        for line in payment.lines:
            print(
                f"  Kỳ {line.installment_no}: phạt {format_money(line.penalty)}, "
                f"lãi {format_money(line.interest)}, gốc {format_money(line.principal)}"
            )
        loan = self.__loans.find(loan_id)
        print(
            f"Dư nợ gốc còn {format_money(loan.outstanding_principal)} – "
            f"trạng thái: {_LOAN_STATUS_LABELS[loan.status]}"
        )

    def __scan_overdue(self) -> None:
        """UC08 – Quét quá hạn."""
        as_of = self.__read_date("Ngày quét")
        overdue = self.__overdue.scan(as_of, self.__teller)
        if not overdue:
            print("Không có khoản vay nào quá hạn.")
            return
        print(f"{'Mã KV':<8}{'Khách':<8}{'Ngày quá hạn':>13}{'Tiền phạt':>14}  Trạng thái")
        for loan in overdue:
            print(
                f"{loan.loan_id:<8}{loan.customer_id:<8}{loan.days_overdue(as_of):>13}"
                f"{format_money(loan.outstanding_penalty(as_of)):>14}"
                f"  {_LOAN_STATUS_LABELS[loan.status]}"
            )

    def __settle(self) -> None:
        """UC08 – Tất toán khoản vay."""
        loan_id = self.__read_loan_id()
        as_of = self.__read_date("Ngày tất toán")
        payoff = self.__payments.get_payoff_amount(loan_id, as_of)
        if payoff > Decimal("0"):
            print(f"Khách còn phải nộp {format_money(payoff)} để tất toán.")
            if input("Thu ngay số tiền này? (c/k): ").strip().lower() == "c":
                payment = self.__payments.collect(loan_id, payoff, as_of, self.__teller)
                print(f"Đã thu {format_money(payment.amount)} – mã giao dịch {payment.payment_id}")
        loan = self.__payments.settle(loan_id, as_of, self.__teller)
        print(f"Khoản vay {loan.loan_id} đã tất toán.")

    def __payment_history(self) -> None:
        loan_id = self.__read_loan_id()
        payments = self.__payments.list_payments(loan_id)
        if not payments:
            print("Khoản vay chưa có giao dịch nào.")
            return
        print(f"{'Mã GD':<8}{'Ngày':<12}{'Số tiền':>14}{'Phạt':>12}{'Lãi':>12}{'Gốc':>14}  GDV")
        for p in payments:
            print(
                f"{p.payment_id:<8}{p.paid_on.strftime('%d/%m/%Y'):<12}"
                f"{format_money(p.amount):>14}{format_money(p.penalty_paid):>12}"
                f"{format_money(p.interest_paid):>12}{format_money(p.principal_paid):>14}"
                f"  {p.teller_id}"
            )

    def __show_debt(self, loan_id: str, as_of: date) -> None:
        """In tình hình nợ để giao dịch viên báo cho khách trước khi thu."""
        loan = self.__loans.find(loan_id)
        next_due = next((i for i in loan.schedule.installments if not i.is_paid()), None)
        if next_due is not None:
            print(
                f"Kỳ cần trả tiếp: kỳ {next_due.no}, đến hạn "
                f"{next_due.due_date.strftime('%d/%m/%Y')} – gốc còn "
                f"{format_money(next_due.remaining_principal)}, lãi còn "
                f"{format_money(next_due.remaining_interest)}"
            )
        for charge in self.__payments.get_penalties(loan_id, as_of):
            print(
                f"  Phạt kỳ {charge.installment_no}: quá hạn {charge.days_overdue} ngày, "
                f"còn phạt {format_money(charge.amount)}"
            )
        print(f"Tổng số tiền để trả hết nợ: {format_money(loan.total_outstanding(as_of))}")

    # ===== Nhập liệu =====

    @staticmethod
    def __read_loan_id() -> str:
        return input("Mã khoản vay (KVxxxx): ").strip().upper()

    @staticmethod
    def __read_date(label: str) -> date:
        """Nhập ngày dd/mm/yyyy; bỏ trống thì lấy hôm nay (cho phép chọn ngày để demo quá hạn)."""
        text = input(f"{label} (dd/mm/yyyy, Enter = hôm nay): ").strip()
        if not text:
            return date.today()
        day, month, year = (int(part) for part in text.split("/"))
        return date(year, month, day)

    @staticmethod
    def __read_money(label: str) -> Decimal:
        """Nhập số tiền, chấp nhận dấu chấm/phẩy ngăn cách hàng nghìn: 8.884.879."""
        text = input(f"{label}: ").strip().replace(".", "").replace(",", "").replace(" ", "")
        try:
            return Decimal(text)
        except InvalidOperation:
            raise ValueError(f"'{text}' không phải số tiền") from None
