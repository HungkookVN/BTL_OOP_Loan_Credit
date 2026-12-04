"""Kiểm thử phần dùng chung: Employee, JsonRepository, EventBus."""

import pytest

from app.domain.common.employee import Employee
from app.domain.common.enums import Role
from app.domain.common.events import LOAN_DISBURSED, EventBus, IEventListener
from app.domain.common.exceptions import EntityNotFoundError
from app.repositories.json_repository import JsonRepository


def test_C01_ma_nhan_vien_sai_tien_to_bao_loi():
    """Mã nhân viên không bắt đầu bằng NV phải báo ValueError."""
    with pytest.raises(ValueError):
        Employee("AB0001", "A", Role.TELLER)


def test_C02_luu_roi_tim_lai_dung_nhan_vien(tmp_path):
    """Lưu nhân viên vào JsonRepository rồi tìm lại phải ra đúng dữ liệu."""
    repo = JsonRepository(tmp_path / "emp.json", Employee.from_dict)
    repo.save(Employee("NV0001", "Nguyễn An", Role.TELLER))
    found = repo.find("NV0001")
    assert found.full_name == "Nguyễn An"
    assert found.role == Role.TELLER


def test_C03_tim_ma_khong_ton_tai_bao_loi(tmp_path):
    """Tìm mã không có trong kho phải báo EntityNotFoundError."""
    repo = JsonRepository(tmp_path / "emp.json", Employee.from_dict)
    with pytest.raises(EntityNotFoundError):
        repo.find("NV9999")


def test_C04_eventbus_gui_dung_su_kien_va_payload():
    """Listener đã đăng ký phải nhận đúng tên sự kiện và payload."""
    received = []

    class FakeListener(IEventListener):
        def on_event(self, event, payload):
            received.append((event, payload))

    bus = EventBus()
    bus.subscribe(LOAN_DISBURSED, FakeListener())
    bus.publish(LOAN_DISBURSED, {"loan_id": "KV0001"})
    assert received == [(LOAN_DISBURSED, {"loan_id": "KV0001"})]
