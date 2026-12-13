"""Hồ sơ vay – Phân hệ 1."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from app.config import get_decimal, get_int
from app.domain.common.enums import LoanType
from app.domain.common.exceptions import InsufficientCollateralError, InvalidCustomerError
from app.domain.origination.application_state import STATE_BY_NAME, ApplicationState, NewState
from app.domain.origination.collateral import Collateral, collateral_from_dict
from app.domain.origination.customer import Customer
from app.domain.origination.scoring import CreditScore
from app.repositories.base import ISerializable


class LoanApplication(ISerializable):
    """Hồ sơ vay. Trạng thái do đối tượng State giữ (mẫu State)."""

    def __init__(self, app_id: str, customer_id: str, amount: Decimal, term_months: int,
                 loan_type: LoanType, collaterals: list[Collateral],
                 created_by: str, created_on: date,
                 state: ApplicationState | None = None,
                 credit_score: CreditScore | None = None,
                 decided_by: str | None = None,
                 decision_note: str | None = None):

        if not app_id.startswith("HS"):
            raise ValueError(f"Mã hồ sơ vay phải bắt đầu bằng 'HS': {app_id}")
        if not customer_id.startswith("KH"):
            raise ValueError(f"Mã khách hàng phải bắt đầu bằng 'KH': {customer_id}")
        if amount<=0:
            raise ValueError("Số tiền vay phải lớn hơn 0")
        max_term=get_int("servicing","products",loan_type.value,"max_term_months")
        if not (1<=term_months<=max_term):
            raise ValueError(f"Kỳ hạn phải từ 1 đến {max_term} tháng cho loại {loan_type.value}")
        if loan_type is LoanType.MORTGAGE and not collaterals:
            raise InsufficientCollateralError("Vay thế chấp phải có ít nhất 1 tài sản đảm bảo")
        for c in collaterals:
            if  c.owner_id != customer_id:
                raise InvalidCustomerError(f"Tài sản {c.collateral_id} thuộc khách {c.owner_id}, không phải khách {customer_id}")
        self.__app_id=app_id
        self.__customer_id=customer_id
        self.__amount=amount
        self.__term_months=term_months
        self.__loan_type=loan_type
        self.__collaterals=list(collaterals)
        self.__created_by=created_by
        self.__created_on=created_on
        self.__credit_score=credit_score
        self.__decided_by= decided_by
        self.__decision_note=decision_note  
        self.__state = state or NewState()

    @property
    def entity_id(self) -> str:
        return self.__app_id

    @property
    def app_id(self):
        return self.__app_id

    @property
    def customer_id(self):
        return self.__customer_id

    @property
    def amount(self):
        return self.__amount

    @property
    def term_months(self):
        return self.__term_months

    @property
    def loan_type(self):
        return self.__loan_type

    @property
    def created_by(self):
        return self.__created_by

    @property
    def created_on(self):
        return self.__created_on

    @property
    def credit_score(self):
        return self.__credit_score

    @property
    def decided_by(self):
        return self.__decided_by

    @property
    def decision_note(self):
        return self.__decision_note

    
    @property
    def collaterals(self):
        return tuple(self.__collaterals)       

    @property
    def status(self):
        return self.__state.name

    @property
    def annual_rate(self) -> Decimal:
       return get_decimal("servicing", "products", self.__loan_type.value,"annual_rate")
        

    def max_loanable(self, as_of: date) -> Decimal:
        return sum((c.loanable_value(as_of) for c in self.__collaterals), Decimal("0"))

    def check_collateral_limit(self, as_of: date) -> None:
        """BR02: vay thế chấp không vượt tổng giá trị được vay của tài sản."""
        if self.__loan_type.value== "mortgage":
            if self.__amount >self.max_loanable(as_of):
                raise InsufficientCollateralError("Vay thế chấp không được vượt tổng giá trị được vay của tài sản")
        else: 
            return      

    def monthly_payment(self) -> Decimal:
        """Tiền phải trả kỳ 1, dùng cho BR04"""
        P=self.__amount
        r=self.annual_rate/12
        n=self.__term_months
        if self.__loan_type is LoanType.MORTGAGE:
            A=P/n+P*r
        else:
            A=P*r/(1-(1+r)**-n)
        return A.quantize(Decimal("1"))
        

    def dti(self, customer: Customer) -> Decimal:
        """(tiền trả kì 1 + nợ hiện có)/ thu nhập hàng tháng"""
        DTI= (self.monthly_payment() + customer.existing_debt)/ customer.monthly_income
        return DTI

    def appraise(self, as_of: date) -> None:
        self.__state.appraise(self, as_of)

    def approve(self,by,score):
        self.__state.approve(self,by,score)

    def reject(self, by,reason):
        self.__state.reject(self,by,reason)

    def mark_disbursed(self):
        self.__state.disburse(self)


    def change_state(self, new_state: ApplicationState) -> None:
        self.__state = new_state

    def record_decision(self, by: str, score: CreditScore | None, note: str | None) -> None:
        self.__decided_by=by
        self.__credit_score=score
        self.__decision_note=note

    # ---------- JSON ----------
    def to_dict(self) -> dict:
        return {
            "app_id": self.__app_id,
            "customer_id": self.__customer_id,
            "amount": str(self.__amount),
            "term_months": self.__term_months,
            "loan_type": self.__loan_type.value,
            "collaterals": [c.to_dict() for c in self.__collaterals],
            "created_by": self.__created_by,
            "created_on": self.__created_on.isoformat(),
            "state": self.status,
            "credit_score": self.__credit_score.to_dict() if self.__credit_score else None,
            "decided_by": self.__decided_by,
            "decision_note": self.__decision_note,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "LoanApplication":
        score_data = data.get("credit_score")
        return cls(
            data["app_id"],
            data["customer_id"],
            Decimal(data["amount"]),
            data["term_months"],
            LoanType(data["loan_type"]),
            [collateral_from_dict(c) for c in data["collaterals"]],
            data["created_by"],
            date.fromisoformat(data["created_on"]),
            state=STATE_BY_NAME[data["state"]](),
            credit_score=CreditScore.from_dict(score_data) if score_data else None,
            decided_by=data.get("decided_by"),
            decision_note=data.get("decision_note"),
        )