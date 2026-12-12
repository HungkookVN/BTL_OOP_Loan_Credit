"""Lịch trả nợ của một khoản vay"""

from decimal import Decimal
from typing import Iterable

from app.domain.common.exceptions import EntityNotFoundError
from app.domain.servicing.installment import Installment


class RepaymentSchedule:
    """Lịch trả nợ: danh sách các kỳ trả nợ của một khoản vay.

    Quan hệ hợp thành (composition): Loan ◆— RepaymentSchedule ◆— Installment. Các kỳ do lịch
    sở hữu, xoá khoản vay thì lịch và các kỳ cũng mất.

    Thuộc tính:
        method_name: tên phương thức trả nợ đã sinh ra lịch này, ví dụ "annuity" (trả góp đều)
            hoặc "equal_principal" (gốc đều).
        installments: các kỳ trả nợ, theo thứ tự kỳ 1, 2, ... Trả ra tuple để bên ngoài không
            thêm/bớt kỳ được.
        total_principal: tổng gốc của mọi kỳ (phải bằng số tiền giải ngân).
        total_interest: tổng lãi của mọi kỳ.
    """

    def __init__(self, method_name: str, installments: Iterable[Installment]) -> None:
        items = list(installments)
        if not isinstance(method_name, str) or not method_name.strip():
            raise ValueError("Tên phương thức trả nợ không được để trống")
        if not items:
            raise ValueError("Lịch trả nợ phải có ít nhất một kỳ")
        for index, item in enumerate(items, start=1):
            if not isinstance(item, Installment):
                raise ValueError(f"Phần tử thứ {index} không phải Installment")
            if item.no != index:
                raise ValueError(f"Các kỳ phải đánh số liên tục: vị trí {index} có kỳ {item.no}")
        self.__method_name = method_name
        self.__installments = items

    @property
    def method_name(self) -> str:
        return self.__method_name

    @property
    def installments(self) -> tuple[Installment, ...]:
        return tuple(self.__installments)  # không trả list gốc

    @property
    def term(self) -> int:
        """Số kỳ của lịch."""
        return len(self.__installments)

    @property
    def total_principal(self) -> Decimal:
        return sum((i.principal for i in self.__installments), Decimal("0"))

    @property
    def total_interest(self) -> Decimal:
        return sum((i.interest for i in self.__installments), Decimal("0"))

    @property
    def total_payable(self) -> Decimal:
        """Tổng gốc + lãi phải trả trong cả lịch (chưa tính tiền phạt)."""
        return self.total_principal + self.total_interest

    def get_installment(self, no: int) -> Installment:
        """Lấy kỳ theo số thứ tự.

        Raises:
            EntityNotFoundError: không có kỳ mang số `no`.
        """
        if not isinstance(no, int) or no < 1 or no > len(self.__installments):
            raise EntityNotFoundError(
                f"Không có kỳ {no!r} trong lịch trả nợ (lịch có {len(self.__installments)} kỳ)"
            )
        return self.__installments[no - 1]

    def to_dict(self) -> dict:
        return {
            "method_name": self.__method_name,
            "installments": [i.to_dict() for i in self.__installments],
        }

    @classmethod
    def from_dict(cls, data: dict) -> "RepaymentSchedule":
        return cls(
            method_name=data["method_name"],
            installments=[Installment.from_dict(d) for d in data["installments"]],
        )
