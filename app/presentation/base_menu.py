"""Khung chung cho mọi menu console (template method)"""


from abc import ABC, abstractmethod
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Callable


from app.domain.common.employee import Employee
from app.domain.common.exceptions import LoanSystemError


class BaseMenu(ABC):
    """run() là khuôn cố định; lớp con chỉ khai báo tiêu đề và danh sách; lớp con chỉ khai báo tiêu đề và danh sách chức năng"""


    def __init__(self,user:Employee)-> None:
        self._user=user

    @abstractmethod
    def _title(self) -> str:
        """Ví dụ: "MENU CÁN BỘ TÍN DUNG"."""

    @abstractmethod
    def _options(self)-> list[tuple[str, Callable[[],None]]]:
        """Danh sách(nhãn, hàm xử lí). Ví dụ:[("Đăng kí khách hàng",self._register_customer),...]"""

    def run(self) -> None :
        options= self._options()
        while True:
            print(f"==={self._title()}===({self._user.full_name})")
            for i,(label,_)in enumerate(options, start=1):
                print(f"{i}. {label}")
            print("0. Đăng xuất")
            choice= self._ask_int("Chọn: ", 0, len(options))
            if choice==0:
                print("Đã đăng xuất")
                return
            handler= options[choice -1][1]
            self._safe_call(handler)

    def _safe_call(self,handler:Callable[[],None])->None:
        """Chạy một chức năng; lỗi nghiệp vụ/ nhập sai thì in ra, không thoát chương trình"""

        try:
            handler()
        except LoanSystemError as e: print(f"[Lỗi] {e}")
        except ValueError as e: print(f" [Dữ liệu không hợp lệ] {e}")

    def _ask_str(self, promt:str)->str:
        s=input(promt).strip()
        while not s:
           print("Không được để trống")
           s= input(promt).strip()
        return s

    def _ask_int(self,promt:str,lo:int,hi:int)-> int:
        while True:
            s=input(promt).strip()
            try:
                n=int(s)
            except ValueError:
                print(f"Nhập số nguyên từ {lo} đến {hi}")
                continue
            if lo<=n<=hi:
                return n
            print(f"Nhập số nguyên từ {lo} đến {hi}")

    def _ask_decimal(self,promt:str,allow_zero:bool = False)-> Decimal:
        while True:
            s=input(promt).strip().replace(".","").replace(",","")
            try:
                value=Decimal(s)
            except InvalidOperation:
                print("Nhập một số, ví dụ 500000000 hoặc 500.000.000")
                continue
            if value >0 or (allow_zero and value==0): 
                return value
            print("số tiền không được âm" if allow_zero else "Số tiền phải lớn hơn 0")
            

    def _ask_date(self,promt:str)-> date:
        while True:
            s=input(promt+ "(YYYY-MM-DD): ").strip()
            try:
                return date.fromisoformat(s)
            except ValueError:
                print("Ngày không hợp lệ. Nhập theo dạng YYYY-MM-DD, ví dụ 1990-05-20.")

    def _ask_choice(self,promt:str, choices:list[str]) -> int:
        """In danh sách lựa chọn đánh số từ 1 , trả về chỉ số (0-based) người chọn"""
        for i,c in enumerate(choices, start=1):
            print(f"{i}. {c}")
        return self._ask_int(promt,1, len(choices))-1


