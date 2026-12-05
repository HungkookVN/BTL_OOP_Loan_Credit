"""Test Phân hệ 2 – Giải ngân & Thu nợ"""

from datetime import date
from decimal import Decimal

from app.domain.servicing.repayment_method import AnnuityMethod, EqualPrincipalMethod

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
