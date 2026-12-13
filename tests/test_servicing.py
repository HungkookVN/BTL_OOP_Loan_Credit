"""Test Phân hệ 2 – Giải ngân & Thu nợ."""

import json
from datetime import date, timedelta
from decimal import Decimal

import pytest

from app.config import get_decimal, get_int
from app.domain.common.employee import Employee
from app.domain.common.enums import InstallmentStatus, LoanStatus, LoanType, Role
from app.domain.common.events import (
    LOAN_DISBURSED,
    LOAN_OVERDUE,
    LOAN_SETTLED,
    PAYMENT_RECEIVED,
    EventBus,
    IEventListener,
)
from app.domain.common.exceptions import (
    EntityNotFoundError,
    InvalidPaymentError,
    InvalidStateTransitionError,
    LoanNotSettleableError,
    PermissionDeniedError,
)
from app.domain.common.interfaces import ApprovedApplication, IApprovedApplicationProvider
from app.domain.servicing.bullet_method import BulletMethod
from app.domain.servicing.loan import Loan
from app.domain.servicing.loan_factory import LoanFactory
from app.domain.servicing.payment import Payment
from app.domain.servicing.product import ConsumerLoanProduct, MortgageLoanProduct
from app.domain.servicing.repayment_method import AnnuityMethod, EqualPrincipalMethod
from app.domain.servicing.student_product import StudentLoanProduct
from app.repositories.json_repository import JsonRepository
from app.services.servicing.loan_service import LoanService
from app.services.servicing.overdue_service import OverdueService
from app.services.servicing.payment_service import PaymentService

LOAN_AMOUNT = Decimal("100000000")  # 100 triệu
ANNUAL_RATE = Decimal("0.12")  # 12%/năm
TERM_MONTHS = 12
DISBURSED_ON = date(2026, 12, 15)


def test_T01_annuity_100m_12_months_total_principal_equals_loan_amount():
    schedule = AnnuityMethod().generate(LOAN_AMOUNT, ANNUAL_RATE, TERM_MONTHS, DISBURSED_ON)

    assert schedule.term == 12
    assert schedule.total_principal == LOAN_AMOUNT
    # Trả góp đều: mọi kỳ (trừ kỳ cuối bù lệch) có tổng gốc + lãi bằng nhau.
    totals = {i.total_due for i in schedule.installments[:-1]}
    assert len(totals) == 1


def test_T02_equal_principal_interest_decreases_each_period():
    schedule = EqualPrincipalMethod().generate(LOAN_AMOUNT, ANNUAL_RATE, TERM_MONTHS, DISBURSED_ON)

    interests = [i.interest for i in schedule.installments]
    assert all(later < earlier for earlier, later in zip(interests, interests[1:]))


def test_T03_last_installment_absorbs_rounding_difference():
    # 100.000.000 / 12 = 8.333.333,33 → 11 kỳ đầu trả 8.333.333, kỳ cuối bù cho đủ 100 triệu.
    schedule = EqualPrincipalMethod().generate(LOAN_AMOUNT, ANNUAL_RATE, TERM_MONTHS, DISBURSED_ON)

    first_eleven = schedule.installments[:-1]
    assert all(i.principal == Decimal("8333333") for i in first_eleven)
    assert schedule.installments[-1].principal == Decimal("8333337")
    assert schedule.total_principal == LOAN_AMOUNT


def make_loan(loan_type: LoanType = LoanType.CONSUMER) -> Loan:
    """Dựng một khoản vay mẫu qua LoanFactory, giống cách LoanService sẽ làm."""
    method = LoanFactory().create_repayment_method(loan_type)
    schedule = method.generate(LOAN_AMOUNT, ANNUAL_RATE, TERM_MONTHS, DISBURSED_ON)
    return Loan(
        loan_id="KV0001",
        app_id="HS0001",
        customer_id="KH0001",
        loan_type=loan_type,
        principal=LOAN_AMOUNT,
        annual_rate=ANNUAL_RATE,
        term_months=TERM_MONTHS,
        disbursed_on=DISBURSED_ON,
        schedule=schedule,
    )


def pay_in_full(loan: Loan, installment_no: int) -> None:
    installment = loan.schedule.get_installment(installment_no)
    loan.record_payment(installment_no, installment.interest, installment.principal)


def test_F01_factory_creates_matching_product_and_method_per_loan_type():
    factory = LoanFactory()

    consumer = factory.create_product(LoanType.CONSUMER)
    mortgage = factory.create_product(LoanType.MORTGAGE)

    assert isinstance(consumer, ConsumerLoanProduct) and not consumer.requires_collateral()
    assert isinstance(mortgage, MortgageLoanProduct) and mortgage.requires_collateral()
    assert consumer.annual_rate == get_decimal("servicing", "products", "consumer", "annual_rate")
    mortgage_max_term = get_int("servicing", "products", "mortgage", "max_term_months")
    assert mortgage.max_term_months == mortgage_max_term
    assert isinstance(factory.create_repayment_method(LoanType.CONSUMER), AnnuityMethod)
    assert isinstance(factory.create_repayment_method(LoanType.MORTGAGE), EqualPrincipalMethod)


def test_F02_factory_accepts_string_loan_type_and_rejects_unknown_one():
    factory = LoanFactory()

    assert isinstance(factory.create_product("mortgage"), MortgageLoanProduct)  # DTO gửi chuỗi
    with pytest.raises(EntityNotFoundError):
        factory.create_product("unknown")


def test_L01_new_loan_is_active_and_outstanding_principal_equals_principal():
    loan = make_loan()

    assert loan.status == LoanStatus.ACTIVE
    assert loan.outstanding_principal == LOAN_AMOUNT


def test_L02_record_payment_reduces_outstanding_principal_and_updates_installment():
    loan = make_loan()
    first = loan.schedule.get_installment(1)

    loan.record_payment(1, first.interest, Decimal("1000000"))
    assert first.status == InstallmentStatus.PARTIAL
    assert loan.outstanding_principal == LOAN_AMOUNT - Decimal("1000000")

    loan.record_payment(1, Decimal("0"), first.principal - Decimal("1000000"))
    assert first.status == InstallmentStatus.PAID


def test_L03_record_payment_over_remaining_raises_error_and_changes_nothing():
    loan = make_loan()
    first = loan.schedule.get_installment(1)

    with pytest.raises(InvalidPaymentError):
        loan.record_payment(1, first.interest, first.principal + Decimal("1"))

    assert first.paid_interest == Decimal("0")  # lỗi xảy ra trước khi ghi bất cứ thứ gì
    assert loan.outstanding_principal == LOAN_AMOUNT


def test_T09_overdue_91_days_loan_becomes_bad_debt():
    loan = make_loan()
    due = loan.schedule.get_installment(1).due_date

    assert loan.classify(due) == LoanStatus.ACTIVE  # đúng hạn chưa tính là quá hạn
    assert loan.classify(due + timedelta(days=10)) == LoanStatus.OVERDUE
    assert loan.classify(due + timedelta(days=90)) == LoanStatus.OVERDUE  # BR07: phải > 90 ngày
    assert loan.classify(due + timedelta(days=91)) == LoanStatus.BAD_DEBT


def test_T10_settle_with_remaining_debt_raises_loan_not_settleable_error():
    loan = make_loan()

    with pytest.raises(LoanNotSettleableError):
        loan.settle()

    assert loan.status == LoanStatus.ACTIVE


def test_L04_settle_after_full_payment_then_loan_rejects_further_payments():
    loan = make_loan()
    for no in range(1, TERM_MONTHS + 1):
        pay_in_full(loan, no)

    with pytest.raises(LoanNotSettleableError):  # còn phạt thì vẫn chưa tất toán
        loan.settle(outstanding_penalty=Decimal("1"))
    loan.settle()

    assert loan.status == LoanStatus.SETTLED
    assert loan.outstanding_principal == Decimal("0")
    with pytest.raises(InvalidStateTransitionError):
        loan.record_payment(1, Decimal("1"), Decimal("0"))


def test_L05_loan_to_dict_from_dict_round_trip_keeps_data_and_is_json_serializable():
    loan = make_loan(LoanType.MORTGAGE)
    pay_in_full(loan, 1)

    data = loan.to_dict()
    restored = Loan.from_dict(json.loads(json.dumps(data)))

    assert restored.to_dict() == data
    assert restored.outstanding_principal == loan.outstanding_principal


# ===== T04–T08 và test tầng service =====

MANAGER = Employee("NV0002", "Trần Trưởng Phòng", Role.MANAGER)
TELLER = Employee("NV0003", "Lê Giao Dịch", Role.TELLER)
OFFICER = Employee("NV0001", "Nguyễn Tín Dụng", Role.OFFICER)


class StubProvider(IApprovedApplicationProvider):
    """Phân hệ 1 giả: giữ trạng thái hồ sơ trong dict, làm đúng hợp đồng của interface."""

    def __init__(self, statuses: dict[str, str], loan_type: str = "consumer") -> None:
        self.statuses = dict(statuses)
        self.loan_type = loan_type

    def get_approved(self, app_id: str) -> ApprovedApplication:
        if app_id not in self.statuses:
            raise EntityNotFoundError(f"Không có hồ sơ {app_id}")
        if self.statuses[app_id] != "approved":
            raise InvalidStateTransitionError(
                f"Hồ sơ {app_id} đang ở trạng thái {self.statuses[app_id]}"
            )
        return ApprovedApplication(
            app_id, "KH0001", LOAN_AMOUNT, TERM_MONTHS, self.loan_type, ANNUAL_RATE
        )

    def mark_disbursed(self, app_id: str) -> None:
        self.get_approved(app_id)
        self.statuses[app_id] = "disbursed"


class EventRecorder(IEventListener):
    def __init__(self) -> None:
        self.events: list[tuple[str, dict]] = []

    def on_event(self, event: str, payload: dict) -> None:
        self.events.append((event, payload))


class ServicingSystem:
    """Ghép các service của Phân hệ 2 với kho JSON tạm và provider giả, như main.py sẽ làm."""

    def __init__(
        self,
        tmp_path,
        statuses: dict[str, str],
        loan_type: str = "consumer",
        factory: LoanFactory | None = None,
    ) -> None:
        self.provider = StubProvider(statuses, loan_type)
        self.loan_repo = JsonRepository(tmp_path / "loans.json", Loan.from_dict)
        self.payment_repo = JsonRepository(tmp_path / "payments.json", Payment.from_dict)
        self.bus = EventBus()
        self.recorder = EventRecorder()
        for event in (LOAN_DISBURSED, PAYMENT_RECEIVED, LOAN_OVERDUE, LOAN_SETTLED):
            self.bus.subscribe(event, self.recorder)
        self.loans = LoanService(self.provider, self.loan_repo, self.bus, factory)
        self.payments = PaymentService(self.loan_repo, self.payment_repo, self.bus)
        self.overdue = OverdueService(self.loan_repo, self.bus)

    def event_names(self) -> list[str]:
        return [name for name, _ in self.recorder.events]


def test_T04_disburse_unapproved_application_raises_invalid_state_transition(tmp_path):
    system = ServicingSystem(tmp_path, {"HS0001": "under_review"})

    with pytest.raises(InvalidStateTransitionError):
        system.loans.disburse("HS0001", DISBURSED_ON, MANAGER)

    assert system.loan_repo.find_all() == []
    assert system.recorder.events == []


def test_T05_disburse_same_application_twice_is_blocked(tmp_path):
    system = ServicingSystem(tmp_path, {"HS0001": "approved"})

    loan = system.loans.disburse("HS0001", DISBURSED_ON, MANAGER)
    with pytest.raises(InvalidStateTransitionError):
        system.loans.disburse("HS0001", DISBURSED_ON, MANAGER)

    assert loan.loan_id == "KV0001"
    assert system.provider.statuses["HS0001"] == "disbursed"
    assert len(system.loan_repo.find_all()) == 1
    assert system.recorder.events == [
        (LOAN_DISBURSED, {"loan_id": "KV0001", "app_id": "HS0001", "amount": LOAN_AMOUNT})
    ]


def test_S01_disburse_more_than_approved_amount_or_without_permission_is_blocked(tmp_path):
    system = ServicingSystem(tmp_path, {"HS0001": "approved"})

    with pytest.raises(InvalidStateTransitionError):
        system.loans.disburse("HS0001", DISBURSED_ON, MANAGER, LOAN_AMOUNT + Decimal("1"))
    with pytest.raises(PermissionDeniedError):
        system.loans.disburse("HS0001", DISBURSED_ON, TELLER)

    assert system.provider.statuses["HS0001"] == "approved"
    assert system.loan_repo.find_all() == []


def test_S02_disbursed_loan_is_saved_and_reloaded_with_same_schedule(tmp_path):
    system = ServicingSystem(tmp_path, {"HS0001": "approved"})
    loan = system.loans.disburse("HS0001", DISBURSED_ON, MANAGER)

    reloaded_repo = JsonRepository(tmp_path / "loans.json", Loan.from_dict)  # đọc lại từ file
    reloaded = reloaded_repo.find(loan.loan_id)

    assert reloaded.to_dict() == loan.to_dict()
    assert system.loans.get_schedule(loan.loan_id, TELLER).term == TERM_MONTHS
    assert reloaded.schedule.method_name == AnnuityMethod.NAME  # vay tiêu dùng → trả góp đều


def test_T06_collect_full_installment_marks_it_paid_and_reduces_outstanding(tmp_path):
    system = ServicingSystem(tmp_path, {"HS0001": "approved"})
    loan = system.loans.disburse("HS0001", DISBURSED_ON, MANAGER)
    first = loan.schedule.get_installment(1)

    payment = system.payments.collect(loan.loan_id, first.total_due, first.due_date, TELLER)

    saved = system.loans.find(loan.loan_id)
    assert saved.schedule.get_installment(1).status == InstallmentStatus.PAID
    assert saved.schedule.get_installment(2).status == InstallmentStatus.UNPAID
    assert saved.outstanding_principal == LOAN_AMOUNT - first.principal
    assert payment.principal_paid == first.principal and payment.penalty_paid == Decimal("0")
    assert system.payments.list_payments(loan.loan_id)[0].payment_id == "GD0001"
    assert system.event_names()[-1] == PAYMENT_RECEIVED


def test_T07_partial_payment_is_allocated_penalty_then_interest_then_principal():
    loan = make_loan(LoanType.MORTGAGE)
    first = loan.schedule.get_installment(1)
    as_of = first.due_date + timedelta(days=10)
    penalty = first.penalty(as_of, loan.annual_rate).amount  # 41.096 (xem T08)

    # Lần 1: tiền ít hơn tiền phạt → chỉ trả được phạt.
    small = Payment("GD0001", loan.loan_id, Decimal("30000"), as_of, TELLER.employee_id)
    small.allocate(loan)
    assert (small.penalty_paid, small.interest_paid, small.principal_paid) == (
        Decimal("30000"),
        Decimal("0"),
        Decimal("0"),
    )

    # Lần 2: trả nốt phạt → hết lãi → 1.000 đồng gốc; kỳ 2 chưa được động tới.
    amount = (penalty - Decimal("30000")) + first.interest + Decimal("1000")
    rest = Payment("GD0002", loan.loan_id, amount, as_of, TELLER.employee_id)
    rest.allocate(loan)
    assert [line.installment_no for line in rest.lines] == [1]
    assert rest.penalty_paid == penalty - Decimal("30000")
    assert rest.interest_paid == first.interest
    assert rest.principal_paid == Decimal("1000")
    assert loan.outstanding_penalty(as_of) == Decimal("0")
    assert first.status == InstallmentStatus.PARTIAL


def test_T08_overdue_10_days_penalty_matches_formula():
    loan = make_loan(LoanType.MORTGAGE)  # gốc đều: gốc kỳ 1 = 8.333.333
    first = loan.schedule.get_installment(1)

    charge = first.penalty(first.due_date + timedelta(days=10), loan.annual_rate)

    # 8.333.333 × 150% × 12% × 10 / 365 = 41.095,89 → làm tròn 41.096
    assert charge.days_overdue == 10
    assert charge.overdue_principal == Decimal("8333333")
    assert charge.amount == Decimal("41096")
    assert first.penalty(first.due_date, loan.annual_rate).amount == Decimal("0")  # chưa quá hạn


def test_S03_payment_over_total_debt_or_not_positive_is_rejected_and_changes_nothing():
    loan = make_loan()
    as_of = loan.schedule.get_installment(1).due_date
    before = loan.to_dict()

    too_much = Payment("GD0001", loan.loan_id, loan.total_outstanding(as_of) + 1, as_of, "NV0003")
    with pytest.raises(InvalidPaymentError):
        too_much.allocate(loan)
    with pytest.raises(InvalidPaymentError):
        Payment("GD0002", loan.loan_id, Decimal("0"), as_of, "NV0003")

    assert loan.to_dict() == before


def test_S04_scan_91_days_overdue_saves_bad_debt_and_publishes_loan_overdue(tmp_path):
    system = ServicingSystem(tmp_path, {"HS0001": "approved"})
    loan = system.loans.disburse("HS0001", DISBURSED_ON, MANAGER)
    as_of = loan.schedule.get_installment(1).due_date + timedelta(days=91)

    overdue = system.overdue.scan(as_of, TELLER)

    assert [l.loan_id for l in overdue] == [loan.loan_id]
    assert system.loans.find(loan.loan_id).status == LoanStatus.BAD_DEBT
    assert system.recorder.events[-1] == (LOAN_OVERDUE, {"loan_id": "KV0001", "days_overdue": 91})
    with pytest.raises(PermissionDeniedError):
        system.overdue.scan(as_of, OFFICER)


def test_S05_settle_requires_penalty_paid_then_publishes_loan_settled(tmp_path):
    system = ServicingSystem(tmp_path, {"HS0001": "approved"})
    loan = system.loans.disburse("HS0001", DISBURSED_ON, MANAGER)
    as_of = loan.schedule.get_installment(1).due_date + timedelta(days=5)
    penalty = system.payments.get_penalties(loan.loan_id, as_of)[0].amount

    # Trả đủ gốc + lãi nhưng thiếu phạt → chưa tất toán được (BR08).
    without_penalty = system.payments.get_payoff_amount(loan.loan_id, as_of) - penalty
    system.payments.collect(loan.loan_id, without_penalty, as_of, TELLER)
    with pytest.raises(LoanNotSettleableError):
        system.payments.settle(loan.loan_id, as_of, TELLER)

    system.payments.collect(
        loan.loan_id, system.payments.get_payoff_amount(loan.loan_id, as_of), as_of, TELLER
    )
    settled = system.payments.settle(loan.loan_id, as_of, TELLER)

    assert settled.status == LoanStatus.SETTLED
    assert system.loans.find(loan.loan_id).status == LoanStatus.SETTLED
    assert system.event_names()[-1] == LOAN_SETTLED
    with pytest.raises(InvalidStateTransitionError):
        system.payments.collect(loan.loan_id, Decimal("1"), as_of, TELLER)


# ===== Demo mở rộng: BulletMethod (Template Method), StudentLoanProduct (Factory Method) =====


def test_E01_bullet_method_pays_interest_monthly_and_principal_at_last_installment():
    schedule = BulletMethod().generate(LOAN_AMOUNT, ANNUAL_RATE, TERM_MONTHS, DISBURSED_ON)
    first_eleven = schedule.installments[:-1]

    assert schedule.method_name == "bullet"
    assert all(i.principal == Decimal("0") for i in first_eleven)
    assert schedule.installments[-1].principal == LOAN_AMOUNT
    # Dư nợ không giảm nên lãi mọi kỳ bằng nhau: 100.000.000 × 12% / 12 = 1.000.000.
    assert {i.interest for i in schedule.installments} == {Decimal("1000000")}
    assert schedule.total_principal == LOAN_AMOUNT


def test_E02_student_loan_registered_into_factory_is_disbursed_without_changing_service(
    tmp_path,
):
    with pytest.raises(EntityNotFoundError):  # chưa đăng ký thì factory mặc định không biết
        LoanFactory().create_product(LoanType.STUDENT)

    factory = LoanFactory()
    factory.register(LoanType.STUDENT, StudentLoanProduct, BulletMethod)
    system = ServicingSystem(tmp_path, {"HS0001": "approved"}, "student", factory)

    loan = system.loans.disburse("HS0001", DISBURSED_ON, MANAGER)

    product = factory.create_product("student")
    assert isinstance(product, StudentLoanProduct) and not product.requires_collateral()
    assert product.annual_rate == get_decimal("servicing", "products", "student", "annual_rate")
    assert loan.loan_type == LoanType.STUDENT
    assert loan.schedule.method_name == BulletMethod.NAME
    assert system.loans.find(loan.loan_id).to_dict() == loan.to_dict()  # lưu/đọc lại được
