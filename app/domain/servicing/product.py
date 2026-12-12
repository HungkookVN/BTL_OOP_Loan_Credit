"""Sản phẩm vay (Phân hệ 2 – Giải ngân & Thu nợ)."""

from abc import ABC, abstractmethod
from decimal import Decimal


class LoanProduct(ABC):
    """Sản phẩm vay – lớp cha của các loại vay (Product trong mẫu Factory Method).

    Thuộc tính:
        name: tên sản phẩm, cố định theo từng lớp con.
        annual_rate: lãi suất niêm yết của sản phẩm, dạng thập phân (Decimal("0.12") = 12%/năm).
            Lãi suất thực của từng khoản vay lấy từ hồ sơ đã duyệt, không lấy từ đây.
        max_term_months: kỳ hạn vay tối đa của sản phẩm, tính theo tháng.
    """

    def __init__(self, name: str, annual_rate: Decimal, max_term_months: int) -> None:
        if not isinstance(name, str) or not name.strip():
            raise ValueError("Tên sản phẩm vay không được để trống")
        self.__name = name
        self.annual_rate = annual_rate
        self.max_term_months = max_term_months

    @property
    def name(self) -> str:
        return self.__name

    @property
    def annual_rate(self) -> Decimal:
        return self.__annual_rate

    @annual_rate.setter
    def annual_rate(self, value: Decimal) -> None:
        if not isinstance(value, Decimal) or not Decimal("0") <= value <= Decimal("1"):
            raise ValueError(f"Lãi suất năm phải là Decimal từ 0 đến 1, nhận được {value!r}")
        self.__annual_rate = value

    @property
    def max_term_months(self) -> int:
        return self.__max_term_months

    @max_term_months.setter
    def max_term_months(self, value: int) -> None:
        if not isinstance(value, int) or isinstance(value, bool) or value < 1:
            raise ValueError(f"Kỳ hạn tối đa phải là số nguyên từ 1 tháng, nhận được {value!r}")
        self.__max_term_months = value

    def is_term_allowed(self, term_months: int) -> bool:
        """Kỳ hạn vay `term_months` có nằm trong giới hạn của sản phẩm không."""
        return isinstance(term_months, int) and 1 <= term_months <= self.__max_term_months

    @abstractmethod
    def requires_collateral(self) -> bool:
        """Sản phẩm có bắt buộc phải có tài sản thế chấp không."""


class ConsumerLoanProduct(LoanProduct):
    """Vay tiêu dùng tín chấp: không cần tài sản thế chấp."""

    NAME = "Vay tiêu dùng tín chấp"

    def __init__(self, annual_rate: Decimal, max_term_months: int) -> None:
        super().__init__(self.NAME, annual_rate, max_term_months)

    def requires_collateral(self) -> bool:
        return False


class MortgageLoanProduct(LoanProduct):
    """Vay thế chấp: bắt buộc có tài sản thế chấp."""

    NAME = "Vay thế chấp"

    def __init__(self, annual_rate: Decimal, max_term_months: int) -> None:
        super().__init__(self.NAME, annual_rate, max_term_months)

    def requires_collateral(self) -> bool:
        return True
