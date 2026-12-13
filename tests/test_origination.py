"""Kiểm thử Phân hệ 1: BR01–BR04 và phân quyền (H01–H05)."""

from datetime import date
from decimal import Decimal
from types import SimpleNamespace

import pytest

from app.domain.common.employee import Employee
from app.domain.common.enums import LoanType, Role
from app.domain.common.events import EventBus
from app.domain.common.exceptions import (
    CreditRejectedError, DebtRatioExceededError, EntityNotFoundError,
    InsufficientCollateralError, InvalidCustomerError, PermissionDeniedError,
)
from app.domain.origination.application import LoanApplication
from app.domain.origination.collateral import collateral_from_dict
from app.domain.origination.customer import customer_from_dict
from app.domain.origination.scoring import IncomeBasedScorer
from app.repositories.json_repository import JsonRepository
from app.services.origination.application_service import ApplicationService
from app.services.origination.approval_service import ApprovalService
from app.services.origination.customer_service import CustomerService
from app.domain.common.events import APPLICATION_APPROVED, IEventListener
from app.domain.common.exceptions import InvalidStateTransitionError
TODAY = date(2026, 12, 10)


@pytest.fixture
def sys(tmp_path):
    """Dựng đủ 3 service trên thư mục tạm + 2 nhân viên."""
    customer_svc = CustomerService(
        JsonRepository(tmp_path / "customers.json", customer_from_dict),
        JsonRepository(tmp_path / "collaterals.json", collateral_from_dict),
    )
    app_svc = ApplicationService(
        JsonRepository(tmp_path / "applications.json", LoanApplication.from_dict),
        customer_svc,
    )
    bus=EventBus()
    approval_svc = ApprovalService(app_svc, customer_svc, IncomeBasedScorer(), bus)
    return SimpleNamespace(
        customers=customer_svc, apps=app_svc, approval=approval_svc, bus=bus,
        officer=Employee("NV0001", "Cán bộ", Role.OFFICER),
        manager=Employee("NV0002", "Quản lý", Role.MANAGER),
    )


def them_khach(s, cccd, income="30000000", debt="1000000", dob=date(1990, 1, 1)):
    """Hàm phụ: đăng ký nhanh một khách cá nhân, trả về đối tượng khách."""
    return s.customers.register_individual(
        s.officer, "Khách test", "0900000000", Decimal(income), Decimal(debt),
        cccd, dob, "Nhân viên", TODAY,
    )


def lap_ho_so_tieu_dung(s, khach, amount="50000000", term=24):
    """Hàm phụ: lập + thẩm định một hồ sơ CONSUMER không tài sản, trả về mã hồ sơ."""
    hs = s.apps.create_application(
        s.officer, khach.customer_id, Decimal(amount), term,
        LoanType.CONSUMER, [], TODAY,
    )
    s.apps.appraise(s.officer, hs.app_id, TODAY)
    return hs.app_id


def test_H01_khach_duoi_18_tuoi_bao_loi(sys):
    """BR01: khách dưới 18 tuổi không được đăng ký, và không bị lưu."""
    with pytest.raises(InvalidCustomerError):
        them_khach(sys, "001200000001", dob=date(2010, 1, 1))
    with pytest.raises(EntityNotFoundError):
        sys.customers.get_customer("KH0001")


def test_H02_vay_vuot_han_muc_tai_san_bao_loi(sys):
    """BR02: vay thế chấp vượt giá trị được vay của tài sản → lỗi, hồ sơ vẫn 'new'."""
    khach = them_khach(sys, "001090000002")
    nha = sys.customers.add_real_estate(
        sys.officer, khach.customer_id, Decimal("800000000"), "SO1", 100, "Hà Nội",
    )
    # Hạn mức được vay = 800 triệu × 0.70 = 560 triệu < 700 triệu
    hs = sys.apps.create_application(
        sys.officer, khach.customer_id, Decimal("700000000"), 120,
        LoanType.MORTGAGE, [nha.collateral_id], TODAY,
    )
    with pytest.raises(InsufficientCollateralError):
        sys.apps.appraise(sys.officer, hs.app_id, TODAY)
    assert sys.apps.get_application(hs.app_id).status == "new"


def test_H03_diem_hang_D_tu_choi(sys):
    """BR03: điểm hạng D → tự từ chối, có lý do."""
    # Nợ 20 triệu / thu nhập 30 triệu = 0.67 → 40 điểm → hạng D
    khach = them_khach(sys, "001090000003", debt="20000000")
    app_id = lap_ho_so_tieu_dung(sys, khach, amount="20000000", term=12)

    with pytest.raises(CreditRejectedError):
        sys.approval.approve(sys.manager, app_id, TODAY)

    hs = sys.apps.get_application(app_id)
    assert hs.status == "rejected"
    assert hs.decision_note


def test_H04_dti_vuot_nguong_tu_choi(sys):
    """BR04: điểm tốt nhưng trả góp + nợ vượt 60% thu nhập → tự từ chối."""
    # Nợ 1 triệu / thu nhập 30 triệu → 90 điểm (hạng A)
    # Vay 500 triệu trong 24 tháng → trả góp ~24 triệu/tháng → DTI ≈ 0.83 > 0.60
    khach = them_khach(sys, "001090000004")
    app_id = lap_ho_so_tieu_dung(sys, khach, amount="500000000", term=24)

    with pytest.raises(DebtRatioExceededError):
        sys.approval.approve(sys.manager, app_id, TODAY)

    assert sys.apps.get_application(app_id).status == "rejected"


def test_H05_nhan_vien_tin_dung_khong_duoc_duyet(sys):
    """Phân quyền: OFFICER không được duyệt; hồ sơ giữ nguyên 'under_review'."""
    khach = them_khach(sys, "001090000005")
    app_id = lap_ho_so_tieu_dung(sys, khach)

    with pytest.raises(PermissionDeniedError):
        sys.approval.approve(sys.officer, app_id, TODAY)

    assert sys.apps.get_application(app_id).status == "under_review"

def duyet_ho_so(s, khach):
    """Hàm phụ: lập + thẩm định + duyệt một hồ sơ tiêu dùng 50 tr / 24 tháng, trả về mã."""
    app_id = lap_ho_so_tieu_dung(s, khach)
    s.approval.approve(s.manager, app_id, TODAY)
    return app_id


def test_H06_trung_cccd_bao_loi(sys):
    """Đăng ký 2 khách cùng CCCD → lần 2 bị chặn."""
    them_khach(sys, "001090000006")
    with pytest.raises(InvalidCustomerError):
        them_khach(sys, "001090000006")


def test_H07_get_approved_tra_dto_dung_du_lieu(sys):
    """Hồ sơ đã duyệt → DTO đúng số tiền, kỳ hạn, loại vay (chuỗi), lãi suất."""
    khach = them_khach(sys, "001090000007")
    app_id = duyet_ho_so(sys, khach)
    dto = sys.apps.get_approved(app_id)
    assert dto.app_id == app_id
    assert dto.customer_id == khach.customer_id
    assert dto.amount == Decimal("50000000")
    assert dto.term_months == 24
    assert dto.loan_type == "consumer"
    assert dto.annual_rate == Decimal("0.14")


def test_H08_danh_dau_giai_ngan_2_lan_bi_chan(sys):
    """BR05 phía PH1: mark_disbursed lần 2 → InvalidStateTransitionError; get_approved cũng bị chặn."""
    app_id = duyet_ho_so(sys, them_khach(sys, "001090000008"))
    sys.apps.mark_disbursed(app_id)
    assert sys.apps.get_application(app_id).status == "disbursed"
    with pytest.raises(InvalidStateTransitionError):
        sys.apps.mark_disbursed(app_id)
    with pytest.raises(InvalidStateTransitionError):
        sys.apps.get_approved(app_id)


def test_H09_doc_lai_tu_json_giu_trang_thai_va_diem(sys, tmp_path):
    """Lưu rồi mở kho mới đọc lại → trạng thái, người duyệt, điểm giữ nguyên."""
    app_id = duyet_ho_so(sys, them_khach(sys, "001090000009"))
    goc = sys.apps.get_application(app_id)

    repo2 = JsonRepository(tmp_path / "applications.json", LoanApplication.from_dict)
    hs = repo2.find(app_id)
    assert hs.status == "approved"
    assert hs.decided_by == "NV0002"
    assert hs.credit_score is not None
    assert hs.credit_score.score == goc.credit_score.score
    assert hs.credit_score.grade == goc.credit_score.grade


def test_H10_duyet_phat_su_kien_application_approved(sys):
    """Observer: duyệt xong → listener nhận đúng 1 sự kiện với payload đúng."""
    class Spy(IEventListener):
        def __init__(self): self.received = []
        def on_event(self, event, payload): self.received.append((event, payload))
    spy = Spy()
    sys.bus.subscribe(APPLICATION_APPROVED, spy)
    app_id = duyet_ho_so(sys, them_khach(sys, "001090000010"))
    assert len(spy.received) == 1
    event, payload = spy.received[0]
    assert event == APPLICATION_APPROVED
    assert payload["app_id"] == app_id
    assert payload["decided_by"] == "NV0002"
