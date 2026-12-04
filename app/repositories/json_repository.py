"""Kho lưu trữ thực thể bằng file JSON"""

import json
from pathlib import Path
from typing import Callable

from app.domain.common.exceptions import EntityNotFoundError
from app.repositories.base import ISerializable, IRepository


class JsonRepository(IRepository):
    """Lưu thực thể dưới dạng dict {mã: dữ liệu} trong một file JSON."""

    def __init__(self, file_path: Path, factory: Callable[[dict], ISerializable]) -> None:
        self.__file_path = file_path
        self.__factory = factory
        self.__records: dict[str, dict] = self.__load()

    def __load(self) -> dict[str, dict]:
        """Đọc file; chưa có file thì trả dict rỗng"""
        if not self.__file_path.exists():
            return {}
        with open(self.__file_path, encoding="utf-8") as f:
            return json.load(f)

    def __write(self) -> None:
        """Ghi toàn bộ self.__records xuống file JSON"""
        self.__file_path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.__file_path, "w", encoding="utf-8") as f:
            json.dump(self.__records, f, ensure_ascii=False, indent=2)

    def save(self, entity: ISerializable) -> None:
        """Lưu thực thể; nếu đã có cùng mã thì ghi đè"""
        self.__records[entity.entity_id] = entity.to_dict()
        self.__write()

    def find(self, entity_id: str) -> ISerializable:
        """Tìm thực thể theo mã. Báo lỗi khi không có thực thể mang mã"""
        try:
            data = self.__records[entity_id]
        except KeyError:
            raise EntityNotFoundError(f"Không tìm thấy thực thể theo mã: {entity_id}")
        return self.__factory(data)

    def find_all(self) -> list[ISerializable]:
        """Lấy tất cả thực thể đang lưu"""
        entities = []
        for data in self.__records.values():
            entity = self.__factory(data)
            entities.append(entity)
        return entities

    def delete(self, entity_id: str) -> None:
        """Xóa thực thể theo mã. Báo lỗi khi không tìm thấy mã cần xóa"""
        try:
            del self.__records[entity_id]
        except KeyError:
            raise EntityNotFoundError(f"Không tìm thấy thực thể cần xóa theo mã: {entity_id}")
        self.__write()

    def next_id(self, prefix: str) -> str:
        """Sinh mã mới, ví dụ next_id("KH") -> "KH0004" khi đang có 3 bản ghi"""
        numbers = []
        for key in self.__records.keys():
            numbers.append(int(key[len(prefix) :]))
        biggest = max(numbers, default=0)
        return f"{prefix}{biggest + 1:04d}"
