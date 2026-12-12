"""Chấm điểm tín dụng- Phân hệ 1"""

from abc import ABC, abstractmethod
from datetime import date
from decimal import Decimal

from app.domain.origination.collateral import Collateral
from app.domain.origination.customer import Customer


class CreditScore:
    """Kết quả chấm điểm tín dụng

    Thuộc tính:
            score: điểm 0-100
            grade: hạng A/B/C/D, tự tính từ score
            scored_at: ngày chấm
            method: tên cách chấm
    """

    def __init__(self, score: int, scored_at: date, method: str):
        if not 0 <= score <= 100:
            raise ValueError("Điểm phải nằm trong khoảng từ 0-100")
        self.__score = score
        self.__scored_at = scored_at
        self.__method = method

    @property
    def score(self):
        return self.__score

    @property
    def scored_at(self):
        return self.__scored_at

    @property
    def method(self):
        return self.__method

    @property
    def grade(self):
        """A ≥ 80, B 65–79, C 50–64, D < 50."""
        if self.__score >= 80:
            self.__grade = "A"
        elif 65 <= self.__score <= 79:
            self.__grade = "B"
        elif 50 <= self.__score <= 64:
            self.__grade = "C"
        else:
            self.__grade = "D"
        return self.__grade

    def is_rejected(self):
        """Hạng D -> bị từ chối tự động"""
        return self.grade == "D"

    def to_dict(self):
        return {
            "score": self.__score,
            "scored_at": self.__scored_at.isoformat(),
            "method": self.__method,
        }

    @classmethod
    def from_dict(cls, data: dict):
        return cls(
            int(data["score"]),
            date.fromisoformat(data["scored_at"]),
            data["method"],
        )


class ICreditScorer(ABC):
    """Cách chấm điểm tín dụng"""

    @abstractmethod
    def score(
        self, customer: Customer, amount: Decimal, collaterals: list[Collateral], as_of: date
    )-> CreditScore:
        """Chấm điểm khách xin vay 'amount' với các tài sản'collaterals'"""


class IncomeBasedScorer(ICreditScorer):
    """Chấm điểm theo tỉ lệ nợ hiện có/ thu nhập hàng tháng"""

    def score(self, customer, amount, collaterals, as_of):
        ratio = customer.existing_debt / customer.monthly_income
        if ratio <= Decimal("0.10"):
            score = 90
        elif ratio <= Decimal("0.30"):
            score = 75
        elif ratio <= Decimal("0.50"):
            score = 60
        else:
            score = 40
        return CreditScore(score, as_of, "income")


class CollateralBasedScorer(ICreditScorer):
    """Chấm theo mức tài sản bảo đảm so với số tiền vay."""

    def score(self, customer, amount, collaterals, as_of):
        total = sum((c.loanable_value(as_of) for c in collaterals), Decimal("0"))
        coverage = total / amount
        if coverage >= Decimal("1.5"):
            score = 90
        elif coverage >= Decimal("1.2"):
            score = 75
        elif coverage >= Decimal("1.0"):
            score = 60
        else:
            score = 40
        return CreditScore(score, as_of, "collateral")
