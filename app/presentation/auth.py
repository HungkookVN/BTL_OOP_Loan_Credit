"""Đăng nhập: kiểm tra tài khoản rồi trả về nhân viên"""

from app.domain.common.account import Account
from app.domain.common.employee import Employee
from app.domain.common.exceptions import EntityNotFoundError, PermissionDeniedError
from app.repositories.base import IRepository


class AuthService:
    def __init__(self, employee_repo: IRepository, account_repo: IRepository) -> None:
        self.__employees=employee_repo
        self.__accounts=account_repo

    def login(self, employee_id:str, password:str)->Employee:
        """Đúng mã + mật khẩu -> trả Employee; sai ->PermissionDeniedError"""
        try:
            account=self.__accounts.find(employee_id)
        except EntityNotFoundError: 
            raise PermissionDeniedError("Sai mã nhân viên hoặc mật khẩu") from None
        if not account.check_password(password):
            raise PermissionDeniedError("Sai mã nhân viên hoặc mật khẩu")
        return self.__employees.find(employee_id)

                                             