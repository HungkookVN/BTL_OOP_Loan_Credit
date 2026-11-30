"""Hợp đồng giữa Phân hệ 1 (Tiếp nhận & Thẩm định) và Phân hệ 2 (Giải ngân & Thu nợ)."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True)
class ApprovedApplication:
    """Dữ liệu hồ sơ đã duyệt mà Phân hệ 1 giao cho Phân hệ 2 (DTO, chỉ đọc).

    Attributes:
        app_id: mã hồ sơ vay, dạng HSxxxx.
        customer_id: mã khách hàng đứng tên khoản vay, dạng KHxxxx.
        amount: số tiền được duyệt cho vay (VND), kiểu Decimal.
        term_months: kỳ hạn vay tính theo tháng, cũng là số kỳ trả nợ.
        loan_type: loại vay, là giá trị của LoanType ("consumer" hoặc "mortgage").
        annual_rate: lãi suất năm dạng thập phân, ví dụ Decimal("0.12") = 12%/năm.
    """

    app_id: str
    customer_id: str
    amount: Decimal
    term_months: int
    loan_type: str
    annual_rate: Decimal


class IApprovedApplicationProvider(ABC):
    """Hợp đồng giữa Phân hệ 1 và Phân hệ 2.

    Phân hệ 1 cài đặt, Phân hệ 2 gọi khi giải ngân.
    """

    @abstractmethod
    def get_approved(self, app_id: str) -> ApprovedApplication:
        """Trả về hồ sơ đã duyệt theo mã.

        Raises:
            EntityNotFoundError: khi không có hồ sơ nào mang mã app_id.
            InvalidStateTransitionError: khi hồ sơ tồn tại nhưng không ở trạng thái
                Đã duyệt (chưa duyệt, bị từ chối, hoặc đã giải ngân rồi).
        """

    @abstractmethod
    def mark_disbursed(self, app_id: str) -> None:
        """Đánh dấu hồ sơ đã giải ngân, để không thể giải ngân lần thứ hai (BR05).

        Phân hệ 2 gọi hàm này ngay sau khi tạo khoản vay thành công.

        Raises:
            EntityNotFoundError: khi không có hồ sơ nào mang mã app_id.
            InvalidStateTransitionError: khi hồ sơ không ở trạng thái Đã duyệt.
        """