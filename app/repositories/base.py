"""Hợp đồng cho tầng dữ liệu: thực thể lưu được (ISerializable) và kho lưu (IRepository)"""

from abc import ABC, abstractmethod


class ISerializable(ABC):
    """Hợp đồng cho mọi thực thể cần lưu xuống file."""

    @property
    @abstractmethod
    def entity_id(self) -> str:
        """Mã định danh duy nhất của thực thể"""

    @abstractmethod
    def to_dict(self) -> dict:
        """Chuyển đối tượng thành dict để ghi xuống JSON"""

    @classmethod
    @abstractmethod
    def from_dict(cls, data: dict) -> "ISerializable":
        """Dựng lại đối tượng từ dict đọc từ JSON"""


class IRepository(ABC):
    """Hợp đồng cho kho lưu trữ thực thể"""

    @abstractmethod
    def save(self, entity: ISerializable) -> None:
        """Lưu thực thể; nếu đã có cùng mã thì ghi đè"""

    @abstractmethod
    def find(self, entity_id: str) -> ISerializable:
        """Tìm thực thể theo mã.

        Raises:
            EntityNotFoundError: khi không có thực thể mang mã entity_id.
        """

    @abstractmethod
    def find_all(self) -> list[ISerializable]:
        """Lấy tất cả thực thể đang lưu"""

    @abstractmethod
    def delete(self, entity_id: str) -> None:
        """Xóa thực thể theo mã"""
