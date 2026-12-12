from abc import abstractmethod
from datetime import date
from decimal import Decimal

from app.config import get_int
from app.domain.common.exceptions import InvalidCustomerError
from app.repositories.base import ISerializable


class Customer(ISerializable):
    """Khách hàng vay vốn (lớp trừu tượng).

    Thuộc tính:
        customer_id: mã khách hàng, dạng KHxxxx.
        full_name: họ tên (cá nhân) hoặc tên doanh nghiệp.
        phone: số điện thoại liên hệ.
        monthly_income: thu nhập hằng tháng (VND), phải > 0.
        existing_debt: tiền trả các khoản nợ khác mỗi tháng (VND), >= 0, dùng tính DTI.
    """

    def __init__(
        self,
        customer_id: str,
        full_name: str,
        phone: str,
        monthly_income: Decimal,
        existing_debt: Decimal,
    ):
        if not customer_id.startswith("KH"):
            raise InvalidCustomerError("ID khác hàng phải bắt đầu bằng 'KH'")
        self.__customer_id = customer_id
        self.__full_name = full_name
        self.__phone = phone
        self.monthly_income = monthly_income
        self.existing_debt = existing_debt

    @property
    def customer_id(self):
        return self.__customer_id

    @property
    def full_name(self):
        return self.__full_name

    @property
    def phone(self):
        return self.__phone

    @property
    def entity_id(self):
        return self.__customer_id

    @property
    def monthly_income(self):
        return self.__monthly_income

    @monthly_income.setter
    def monthly_income(self, value: Decimal):
        if value <= 0:
            raise InvalidCustomerError("Thu nhập hàng tháng phải lớn hơn 0")
        self.__monthly_income = value

    @property
    def existing_debt(self):
        return self.__existing_debt

    @existing_debt.setter
    def existing_debt(self, value: Decimal):
        if value < 0:
            raise InvalidCustomerError("Khoản nợ khác phải lớn hơn hoặc bằng 0")
        self.__existing_debt = value

    @abstractmethod
    def get_id_document(self):
        """Giấy tờ định danh: CCCD(cá nhân) hoặc mã số thuế (Doanh Nghiệp)"""


class IndividualCustomer(Customer):
    """Khách hàng cá nhân.

    Thuộc tính (ngoài các thuộc tính của Customer):
        national_id: số CCCD, đúng 12 chữ số.
        date_of_birth: ngày sinh; tuổi phải trong khoảng min_age–max_age (BR01).
        occupation: nghề nghiệp.
    """

    def __init__(
        self,
        customer_id: str,
        full_name: str,
        phone: str,
        monthly_income: Decimal,
        existing_debt: Decimal,
        national_id: str,
        date_of_birth: date,
        occupation: str,
    ) -> None:
        super().__init__(customer_id, full_name, phone, monthly_income, existing_debt)
        if not (len(national_id) == 12 and national_id.isdigit()):
            raise InvalidCustomerError(f"CCCD phải gồm đúng 12 chữ số: {national_id}")
        self.__national_id = national_id
        self.__date_of_birth = date_of_birth
        self.__occupation = occupation

    def age(self, on: date):
        """Tuổi tịa ngày 'on'"""
        years = on.year - self.__date_of_birth.year
        if (on.month, on.day) < (self.__date_of_birth.month, self.__date_of_birth.day):
            years -= 1
        return years

    def check_age_eligible(self, as_of: date):
        """BR01 - Khách hàng cá nhân phải từ 18 đến 65 tuổi tại thời điểm vay"""
        age = self.age(as_of)
        min_age = get_int("origination", "min_age")
        max_age = get_int("origination", "max_age")
        if not (min_age <= age <= max_age):
            raise InvalidCustomerError(
                f"Khách hàng {age} tuổi, phải từ {min_age} đến {max_age} tuổi"
            )

    @property
    def national_id(self):
        return self.__national_id

    @property
    def date_of_birth(self):
        return self.__date_of_birth

    @property
    def occupation(self):
        return self.__occupation

    def get_id_document(self):
        return self.__national_id

    def to_dict(self) -> dict:
        """Chuyển sang dict để lưu JSON."""
        return {
            "type": "individual",
            "customer_id": self.customer_id,
            "full_name": self.full_name,
            "phone": self.phone,
            "monthly_income": str(self.monthly_income),
            "existing_debt": str(self.existing_debt),
            "national_id": self.__national_id,
            "date_of_birth": self.__date_of_birth.isoformat(),
            "occupation": self.__occupation,
        }

    @classmethod
    def from_dict(cls, data):
        return cls(
            data["customer_id"],
            data["full_name"],
            data["phone"],
            Decimal(data["monthly_income"]),
            Decimal(data["existing_debt"]),
            data["national_id"],
            date.fromisoformat(data["date_of_birth"]),
            data["occupation"],
        )


class CorporateCustomer(Customer):
    """Khách hàng doanh nghiệp.

    Thuộc tính (ngoài các thuộc tính của Customer):
        tax_code: mã số thuế, 10 hoặc 13 chữ số.
        representative: người đại diện theo pháp luật.
        annual_revenue: doanh thu năm (VND).
    """

    def __init__(
        self,
        customer_id: str,
        full_name: str,
        phone: str,
        monthly_income: Decimal,
        existing_debt: Decimal,
        tax_code: str,
        representative: str,
        annual_revenue: Decimal,
    ):
        super().__init__(customer_id, full_name, phone, monthly_income, existing_debt)
        if not ((len(tax_code) in (10, 13)) and tax_code.isdigit()):
            raise InvalidCustomerError(f"Mã số thuế phải gồm 10 chữ số hoặc 13 chữ số : {tax_code}")
        self.__tax_code = tax_code
        self.__representative = representative
        self.__annual_revenue = annual_revenue

    @property
    def tax_code(self):
        return self.__tax_code

    @property
    def representative(self):
        return self.__representative

    @property
    def annual_revenue(self):
        return self.__annual_revenue

    def get_id_document(self):
        return self.__tax_code

    def to_dict(self):
        return {
            "type": "corporate",
            "customer_id": self.customer_id,
            "full_name": self.full_name,
            "phone": self.phone,
            "monthly_income": str(self.monthly_income),
            "existing_debt": str(self.existing_debt),
            "tax_code": self.__tax_code,
            "representative": self.__representative,
            "annual_revenue": str(self.__annual_revenue),
        }

    @classmethod
    def from_dict(cls, data):
        return cls(
            data["customer_id"],
            data["full_name"],
            data["phone"],
            Decimal(data["monthly_income"]),
            Decimal(data["existing_debt"]),
            data["tax_code"],
            data["representative"],
            Decimal(data["annual_revenue"]),
        )


def customer_from_dict(data: dict):
    """Đọc khóa \"type\" để dựng lớp con"""

    if data["type"] == "individual":
        return IndividualCustomer.from_dict(data)
    if data["type"] == "corporate":
        return CorporateCustomer.from_dict(data)
    raise ValueError(f"Loại khách hàng không hợp lệ: {data['type']}")
