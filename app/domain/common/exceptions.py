"""Hệ thống ngoại lệ nghiệp vụ dùng chung cho 2 phân hệ"""


class LoanSystemError(Exception):
    """Lớp gốc của mọi lỗi nghiệp vụ trong hệ thống"""


class EntityNotFoundError(LoanSystemError):
    """Không tìm thấy đối tượng theo mã."""


#=== Phân hệ 1 -Tiếp nhận và thẩm định ===
class InvalidCustomerError(LoanSystemError):
    """Khách hàng không hợp lệ"""


class InsufficientCollateralError(LoanSystemError):
    """Tài sản thế chấp không đủ"""


class CreditRejectedError(LoanSystemError):
    """Điểm tín dụng bị từ chối"""


class DebtRatioExceededError(LoanSystemError):
    """DTI vượt ngưỡng"""


class PermissionDeniedError(LoanSystemError):
    """Nhân viên không đủ quyền duyệt"""


#=== Phân hệ 2- Giải ngân và thu nợ ===
class InvalidStateTransitionError(LoanSystemError):
    """Thao tác không hợp lệ với trạng thái hiện tại của hồ sơ/khoản vay"""


class InvalidPaymentError(LoanSystemError):
    """Số tiền trả nợ không hợp lệ"""


class LoanNotSettleableError(LoanSystemError):
    """Chưa đủ điều kiện tất toán"""
