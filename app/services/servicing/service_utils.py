"""Hàm dùng chung cho các service của Phân hệ 2."""

from app.domain.common.employee import Employee
from app.domain.common.exceptions import PermissionDeniedError
from app.repositories.base import IRepository


def require_permission(employee: Employee, action: str, label: str) -> None:
    """Chặn nhân viên không có quyền `action` (bảng quyền nằm trong Employee).

    Raises:
        PermissionDeniedError: vai trò của nhân viên không được làm thao tác này.
    """
    if not isinstance(employee, Employee) or not employee.can(action):
        who = employee.employee_id if isinstance(employee, Employee) else repr(employee)
        raise PermissionDeniedError(f"Nhân viên {who} không có quyền {label}")


def next_id(repo: IRepository, prefix: str) -> str:
    """Sinh mã mới lớn hơn mã lớn nhất đang có, ví dụ "KV0003" → "KV0004".

    Chỉ dùng các hàm có trong IRepository để service không phụ thuộc JsonRepository.
    """
    numbers = [int(e.entity_id[len(prefix) :]) for e in repo.find_all()]
    return f"{prefix}{max(numbers, default=0) + 1:04d}"
