"""Kiểm thử tích hợp 2 phân hệ qua main.build_services."""

from datetime import date
from decimal import Decimal

import pytest

from app.domain.common.employee import Employee
from app.domain.common.enums import LoanType, Role
from main import build_services

TODAY = date(2026, 12, 13)


@pytest.mark.parametrize("loan_type, amount, term, has_collateral", [
    (LoanType.CONSUMER, "50000000", 24, False),
    (LoanType.MORTGAGE, "500000000", 120, True),
])
def test_I01_tien_tra_ky_1_PH1_khop_lich_tra_no_PH2(tmp_path, loan_type, amount, term, has_collateral):
    """Số PH1 dùng xét DTI phải bằng tổng tiền kỳ 1 trong lịch trả nợ của PH2 (sai số ≤ 1đ)."""
    s = build_services(tmp_path)
    off = Employee("NV0001", "Cán bộ", Role.OFFICER)
    man = Employee("NV0002", "Quản lý", Role.MANAGER)
    khach = s["customers"].register_individual(
        off, "Khách tích hợp", "0900000000", Decimal("50000000"), Decimal("0"),
        "001090000099", date(1990, 1, 1), "Kỹ sư", TODAY,
    )
    ids = []
    if has_collateral:
        nha = s["customers"].add_real_estate(
            off, khach.customer_id, Decimal("900000000"), "GCN-I01", 90.0, "Hà Nội",
        )
        ids = [nha.collateral_id]

    app = s["apps"].create_application(
        off, khach.customer_id, Decimal(amount), term, loan_type, ids, TODAY,
    )
    s["apps"].appraise(off, app.app_id, TODAY)
    app = s["approval"].approve(man, app.app_id, TODAY)
    assert app.status == "approved"

    loan = s["loans"].disburse(app.app_id, TODAY, man)
    assert loan.principal == Decimal(amount)
    assert loan.term_months == term
    assert s["apps"].get_application(app.app_id).status == "disbursed"

    ky1 = loan.schedule.get_installment(1).total_due
    assert abs(app.monthly_payment() - ky1) <= 1
