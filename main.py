"""Khởi chạy chương trình: tạo các kho dữ liệu và service, nối Phân hệ 1 với Phân hệ 2."""

import tempfile
from datetime import date
from decimal import Decimal
from pathlib import Path

from app.domain.common.employee import Employee
from app.domain.common.enums import LoanType, Role
from app.domain.common.events import EventBus
from app.domain.common.exceptions import LoanSystemError
from app.domain.origination.application import LoanApplication
from app.domain.origination.collateral import collateral_from_dict
from app.domain.origination.customer import customer_from_dict
from app.domain.origination.scoring import IncomeBasedScorer
from app.repositories.json_repository import JsonRepository
from app.services.origination.application_service import ApplicationService
from app.services.origination.approval_service import ApprovalService
from app.services.origination.customer_service import CustomerService
from app.domain.servicing.bullet_method import BulletMethod
from app.domain.servicing.loan import Loan
from app.domain.servicing.loan_factory import LoanFactory
from app.domain.servicing.payment import Payment
from app.domain.servicing.student_product import StudentLoanProduct
from app.services.servicing.loan_service import LoanService
from app.services.servicing.overdue_service import OverdueService
from app.services.servicing.payment_service import PaymentService


def build_services(data_dir: Path) -> dict:
    """Lắp toàn bộ service. data_dir: thư mục chứa các file JSON."""
    bus = EventBus()
    customer_svc = CustomerService(
        JsonRepository(data_dir / "customers.json", customer_from_dict),
        JsonRepository(data_dir / "collaterals.json", collateral_from_dict),
    )
    app_svc = ApplicationService(
        JsonRepository(data_dir / "applications.json", LoanApplication.from_dict), customer_svc
    )
    approval_svc = ApprovalService(app_svc, customer_svc, IncomeBasedScorer(), bus)

    # Phân hệ 2: app_svc được tiêm vào LoanService dưới dạng IApprovedApplicationProvider.
    # Vay sinh viên (demo mở rộng) chỉ cần đăng ký vào factory, không sửa LoanService.
    factory = LoanFactory()
    factory.register(LoanType.STUDENT, StudentLoanProduct, BulletMethod)
    loan_repo = JsonRepository(data_dir / "loans.json", Loan.from_dict)
    payment_repo = JsonRepository(data_dir / "payments.json", Payment.from_dict)
    loan_svc = LoanService(app_svc, loan_repo, bus, factory)
    payment_svc = PaymentService(loan_repo, payment_repo, bus)
    overdue_svc = OverdueService(loan_repo, bus)

    return {
        "bus": bus,
        "customers": customer_svc,
        "apps": app_svc,
        "approval": approval_svc,
        "loans": loan_svc,
        "payments": payment_svc,
        "overdue": overdue_svc,
    }


def demo_m1() -> None:
    """Chạy thử trọn luồng ."""
    today = date.today()
    officer = Employee("NV0001", "Cán bộ tín dụng", Role.OFFICER)
    manager = Employee("NV0002", "Trưởng phòng", Role.MANAGER)
    teller = Employee("NV0003", "Giao dịch viên", Role.TELLER)

    with tempfile.TemporaryDirectory() as tmp:
        s = build_services(Path(tmp))
        customers, apps, approval, loans = s["customers"], s["apps"], s["approval"], s["loans"]

        try:
            # Đăng ký khách cá nhân (thu nhập 30 tr, nợ 1 tr)
            khach = customers.register_individual(
                officer, "Nguyễn Văn A", "0912345678", Decimal("30000000"), Decimal("1000000"),
                "001090000001", date(1990, 5, 20), "Kỹ sư", today,
            )
            print(f"[1] Khách hàng: {khach.customer_id} – {khach.full_name}")

            # Thêm căn nhà 800 tr
            nha = customers.add_real_estate(
                officer, khach.customer_id, Decimal("800000000"), "GCN-0001", 80.0, "Hà Nội"
            )
            print(f"[2] Tài sản: {nha.collateral_id}")

            # Lập hồ sơ thế chấp 500 tr / 120 tháng
            hs = apps.create_application(
                officer, khach.customer_id, Decimal("500000000"), 120, LoanType.MORTGAGE,
                [nha.collateral_id], today,
            )
            app_id = hs.app_id
            print(f"[3] Hồ sơ: {app_id} – {hs.status}")

            # Thẩm định
            hs = apps.appraise(officer, app_id, today)
            print(f"[4] Sau thẩm định: {hs.status}")

            # Duyệt
            hs = approval.approve(manager, app_id, today)
            print(f"[5] Sau duyệt: {hs.status} | hạng {hs.credit_score.grade} "
                  f"| trả góp/tháng {hs.monthly_payment()}")

            # Giải ngân (Phân hệ 2)
            if loans is None:
                # Tạm thời khi chưa có code PH2: gọi thẳng interface như PH2 sẽ gọi
                dto = apps.get_approved(app_id)
                print(f"[6] (tạm) PH2 nhận DTO: {dto}")
                apps.mark_disbursed(app_id)
            else:
                loan = loans.disburse(app_id, today, manager)
                print(f"[6] Giải ngân {loan.loan_id}")
                sch = loan.schedule
                print(f"    Lịch trả nợ: {sch.term} kỳ, tổng lãi {sch.total_interest}, "
                      f"tổng phải trả {sch.total_payable}")
                for ins in sch.installments[:3]:
                    print(f"    Kỳ {ins.no}: {ins.due_date}  gốc {ins.principal}  lãi {ins.interest}")

                # Thu nợ kỳ 1 đúng hạn (UC07)
                first = sch.get_installment(1)
                pay = s["payments"].collect(loan.loan_id, first.total_due, first.due_date, teller)
                print(f"    Thu kỳ 1: {pay.payment_id} – lãi {pay.interest_paid}, "
                      f"gốc {pay.principal_paid}; dư nợ gốc còn "
                      f"{s['loans'].find(loan.loan_id).outstanding_principal}")
            print(f"    Hồ sơ {app_id} giờ là: {apps.get_application(app_id).status}")
        except LoanSystemError as e:
            print("Lỗi:", e)
            return

        # Giải ngân lần 2 → phải bị chặn (BR05)
        try:
            if loans is None:
                apps.mark_disbursed(app_id)
            else:
                loans.disburse(app_id, today, manager)
            print("[7] SAI: giải ngân lần 2 không bị chặn")
        except LoanSystemError as e:
            print(f"[7] Chặn đúng: {e}")


if __name__ == "__main__":
    demo_m1()
