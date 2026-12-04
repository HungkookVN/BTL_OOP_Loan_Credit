"""Sự kiện dùng chung và EventBus"""

from abc import ABC, abstractmethod


# ===== Tên sự kiện =====
#Phân hệ 1
APPLICATION_APPROVED = "application_approved"
APPLICATION_REJECTED = "application_rejected"

# Phân hệ 2 
LOAN_DISBURSED = "loan_disbursed"
PAYMENT_RECEIVED = "payment_received"
LOAN_OVERDUE = "loan_overdue"
LOAN_SETTLED = "loan_settled"


ALL_EVENTS = (
    APPLICATION_APPROVED,
    APPLICATION_REJECTED,
    LOAN_DISBURSED,
    PAYMENT_RECEIVED,
    LOAN_OVERDUE,
    LOAN_SETTLED,
)


class IEventListener(ABC):
    """Hợp đồng cho đối tượng muốn nhận sự kiện"""

    @abstractmethod
    def on_event(self, event: str, payload:dict)->None:
        ...


class EventBus:
    """Nơi đăng kí và phát sự kiện"""

    def __init__(self) -> None:
        self.__listeners: dict[str, list[IEventListener]] = {}

    def subscribe(self, event: str , listener: IEventListener) -> None:
        """Đăng kí listener nhận sự kiện event"""
        self.__listeners.setdefault(event, []).append(listener) 

    def publish(self, event: str, payload:dict) -> None:
        """Báo sự kiện cho mọi listener đã đăng ký"""

        for listener in self.__listeners.get(event,[]):
            listener.on_event(event,payload)
