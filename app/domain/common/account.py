"""Tài khoản đăng nhập của nhân viên"""
import hashlib
import secrets

from app.repositories.base import ISerializable


class Account(ISerializable):
    """Mã nhân viên + mật khẩu đã băm, không bao giờ lưu hay trả ra mật khẩu gốc"""

    def __init__(self,employee_id: str, salt:str, password_hash: str) -> None:
        if  not employee_id.startswith("NV"):
            raise ValueError("Mã nhân viên phải bắt đầu bằng 'NV'")
        self.__employee_id=employee_id
        self.__salt=salt
        self.__password_hash=password_hash

    @classmethod
    def create(cls,employee_id:str, password:str)->"Account":
        """Tạo tài khoản mới từ mật khẩu gốc"""
        if not password.strip() or len(password) < 6:
            raise ValueError("Mật khẩu phải có ít nhất 6 ký tự")
        salt=secrets.token_hex(8)
        return cls(employee_id,salt, cls._hash(salt,password))

    @staticmethod
    def _hash(salt:str,password:str) -> str:
        return hashlib.sha256((salt+password).encode("utf-8")).hexdigest()

    def check_password(self,password:str) -> bool:
        return self._hash(self.__salt,password) == self.__password_hash
        

    @property
    def employee_id(self)->str:
        return self.__employee_id

    @property
    def entity_id(self):
        return self.__employee_id

    def to_dict(self):
        return {"employee_id":self.__employee_id,
                "salt":self.__salt,
                "password_hash":self.__password_hash}

    @classmethod
    def from_dict(cls, data):
        return cls(data["employee_id"],
                   data["salt"],
                   data["password_hash"])
    