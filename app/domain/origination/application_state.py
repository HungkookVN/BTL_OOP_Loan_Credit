"""Trạng thái hồ sơ vay – mẫu State."""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import date
from typing import TYPE_CHECKING

from app.domain.common.exceptions import InvalidStateTransitionError

if TYPE_CHECKING:                       
    from app.domain.origination.application import LoanApplication
    from app.domain.origination.scoring import CreditScore


class ApplicationState(ABC):
    """State: mỗi trạng thái quyết định thao tác nào được phép.
    """

    @property
    @abstractmethod
    def name(self) -> str:
        """Tên trạng thái, dùng để lưu JSON và hiển thị."""

    def appraise(self, app: LoanApplication, as_of: date) -> None:
        self._deny("thẩm định")

    def approve(self, app: LoanApplication, by: str, score: CreditScore) -> None:
        self._deny("phê duyệt")

    def reject(self, app: LoanApplication, by: str, reason: str) -> None:
        self._deny("từ chối")

    def disburse(self, app: LoanApplication) -> None:
        self._deny("giải ngân")

    def _deny(self, action: str) -> None:
        raise InvalidStateTransitionError(f"Không thể {action} khi hồ sơ đang ở trạng thái '{self.name}'")


class NewState(ApplicationState):
    @property
    def name(self) -> str:
        return "new"

    def appraise(self, app: LoanApplication, as_of: date) -> None:
        app.check_collateral_limit(as_of)          # BR02 – sai thì ném lỗi, không chuyển trạng thái
        app.change_state(UnderReviewState())
 

class UnderReviewState(ApplicationState):
    """Đang xét duyệt: đã thẩm định tài sản xong, chờ quyết định """
    @property
    def name(self):
        return "under_review"

    def approve(self, app:LoanApplication, by:str, score:CreditScore):
        app.record_decision(by,score,None)
        app.change_state(ApprovedState())

    def reject(self, app:LoanApplication, by:str, reason:str):
        app.record_decision(by,None,reason)
        app.change_state(RejectedState())


class ApprovedState(ApplicationState):
    """Đã duyệt: Chờ giải ngân"""

    @property
    def name(self):
        return "approved"

    def disburse(self, app):
        app.change_state(DisbursedState())


class RejectedState(ApplicationState):
    """Bị từ chối- trạng thái kết thúc, không thao tác nào hợp lệ"""

    @property
    def name(self):
        return "rejected"


class DisbursedState(ApplicationState):
    """Đã giải ngân- trạng thái kết thúc, hồ sơ chuyển sang phân hệ 2"""

    @property
    def name(self):
        return "disbursed"

    


STATE_BY_NAME = {                                
    "new": NewState,
    "under_review": UnderReviewState,
    "approved": ApprovedState,
    "rejected": RejectedState,
    "disbursed": DisbursedState,
}