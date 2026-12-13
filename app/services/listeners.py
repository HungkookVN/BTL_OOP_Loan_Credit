"""Listener nhận sự kiện từ EventBus (mẫu Observer). Dùng chung cho 2 phân hệ."""

from datetime import datetime
from pathlib import Path

from app.domain.common.events import (
    APPLICATION_APPROVED, APPLICATION_REJECTED, LOAN_DISBURSED, IEventListener,
)


class AuditLogger(IEventListener):
    """Ghi MỌI sự kiện vào file nhật ký, mỗi sự kiện một dòng."""

    def __init__(self, log_path: Path) -> None:
        self.__log_path = log_path

    def on_event(self, event: str, payload: dict) -> None:
        line = f"{datetime.now():%Y-%m-%d %H:%M:%S} | {event} | {payload}\n"
        self.__log_path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.__log_path, "a", encoding="utf-8") as f:
            f.write(line)


class CustomerNotifier(IEventListener):
    """Giả lập gửi thông báo cho khách: in ra màn hình."""

    def on_event(self, event: str, payload: dict) -> None:
        if event == APPLICATION_APPROVED:
            print(f"[Thông báo → {payload['customer_id']}] Hồ sơ {payload['app_id']} "
                  f"đã được duyệt (hạng {payload['grade']}).")
        elif event == APPLICATION_REJECTED:
            print(f"[Thông báo → {payload['customer_id']}] Hồ sơ {payload['app_id']} "
                  f"bị từ chối: {payload['reason']}")
        elif event == LOAN_DISBURSED:
            print(f"[Thông báo] Hồ sơ {payload['app_id']} đã giải ngân {payload['amount']} đ "
                  f"(khoản vay {payload['loan_id']}).")
