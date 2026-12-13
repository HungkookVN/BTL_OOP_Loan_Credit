"""Các enum dùng chung cho hệ thống"""

from enum import Enum


class Role(Enum):
    """Vai trò nhân viên."""

    OFFICER = "officer"  # Cán bộ tín dụng
    MANAGER = "manager"  # Quản lí
    TELLER = "teller"  # Giao dịch viên


class LoanType(Enum):
    """Loại sản phẩm vay"""

    CONSUMER = "consumer" #Vay tiêu dùng không bắt buộc có tài sản đảm bảo
    MORTGAGE = "mortgage" #Vay thế chấp phải có ít nhất 1 tài sản
    STUDENT = "student"  # Vay sinh viên – Hùng, demo mở rộng Factory Method (StudentLoanProduct)


class LoanStatus(Enum):
    """Trạng thái khoản vay (Phân hệ 2)"""

    ACTIVE = "active"
    OVERDUE = "overdue"
    BAD_DEBT = "bad_debt"
    SETTLED = "settled"


class InstallmentStatus(Enum):
    """Trạng thái một kỳ trả nợ (Phân hệ 2)."""

    UNPAID = "unpaid"
    PARTIAL = "partial"
    PAID = "paid"
