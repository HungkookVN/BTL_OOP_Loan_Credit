"""Lớp Nhân viên - dùng chung cho cả 2 phân hệ"""

from app.domain.common.enums import Role
from app.repositories.base import ISerializable
from app.domain.common.exceptions import PermissionDeniedError


class Employee(ISerializable):
    """Nhân viên ngân hàng; quyền thao tác phụ thuộc vai trò"""

    # Bảng quyền - thuộc tính cấp lớp (dùng chung cho mọi nhân viên)
    _PERMISSIONS: dict[Role, set[str]] = {
        Role.OFFICER: {"create_customer", "create_application", "appraise","create_collateral"},
        Role.MANAGER: {"approve", "reject", "disburse"},
        Role.TELLER: {"view_schedule", "collect_payment", "process_overdue", "settle"},
    }

    def __init__(self, employee_id: str, full_name: str, role: Role) -> None:
        if not employee_id.startswith("NV"):
            raise ValueError(f"Mã nhân viên phải bắt đầu bằng 'NV': {employee_id}")
        self.__employee_id = employee_id
        self.__full_name = full_name
        self.__role = role

    @property
    def employee_id(self) -> str:
        """Mã nhân viên, dạng NVxxxx."""
        return self.__employee_id

    @property
    def entity_id(self) -> str:
        """Mã định danh theo hợp đồng ISerializable – chính là mã nhân viên."""
        return self.__employee_id

    @property
    def full_name(self) -> str:
        """Họ tên nhân viên."""
        return self.__full_name

    @property
    def role(self) -> Role:
        """Vai trò nhân viên (chỉ đọc)."""
        return self.__role

    def can(self, action: str) -> bool:
        """True nếu vai trò nhân viên được phép thực hiện action."""
        return action in self._PERMISSIONS[self.__role]

    def require(self, action:str) -> None:
        """Báo PermissionDeniedError nếu nhân viên không có quyền action"""

        if not self.can(action):
            raise PermissionDeniedError(f"Nhân viên {self.__employee_id} ({self.__role.value}) không có quyền thực hiện '{action}'")
    
    def to_dict(self) -> dict:
        """Chuyển sang dict để lưu JSON (Role lưu theo .value)."""
        return {
            "employee_id": self.__employee_id,
            "full_name": self.__full_name,
            "role": self.__role.value,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Employee":
        """Tạo Employee từ dict đọc ra từ JSON."""
        return cls(data["employee_id"], data["full_name"], Role(data["role"]))  # chuỗi -> Enum
