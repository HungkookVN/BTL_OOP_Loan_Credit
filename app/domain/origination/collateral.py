"""Tài sản thế chấp - Phân hệ 1 (UC03, BR02)"""

from abc import abstractmethod
from datetime import date
from decimal import Decimal


from app.config import get_decimal
from app.domain.common.exceptions import InvalidCustomerError
from app.repositories.base import ISerializable


class Collateral(ISerializable):
    """Tài sản thế chấp(lớp trừu tượng).

    Thuộc tính:
            collateral_id: mã tài sản, dạng TSxxxx
            owner_id: mã khách hàng sở hữ tài sản
            market_value: giá thị trường khai báo (VND), >0

    """

    def __init__(self, collateral_id: str, owner_id: str, market_value: Decimal):
        if not collateral_id.startswith("TS"):
            raise InvalidCustomerError(f"Mã tài sản phải bắt đầu bằng 'TS': {collateral_id}")
        if not owner_id.startswith("KH"):
            raise InvalidCustomerError(f"Mã chủ sở hữu phải bắt đầu bằng 'KH': {owner_id}")
        self.__collateral_id = collateral_id
        self.__owner_id = owner_id
        self.market_value = market_value

    @property
    def collateral_id(self):
        return self.__collateral_id

    @property
    def owner_id(self):
        return self.__owner_id

    @property
    def market_value(self):
        return self.__market_value

    @property
    def entity_id(self):
        return self.__collateral_id

    @market_value.setter
    def market_value(self, value):
        if value <= 0:
            raise InvalidCustomerError(f"Tài sản thế chấp phải có giá trị <0: {value}")
        self.__market_value = value

    @abstractmethod
    def appraise(self, as_of: date):
        """Giá thẩm định tại ngày as_of"""

    @abstractmethod
    def ltv_ratio(self):
        """Tỷ lệ cho vay tối đa trên giá thẩm định (đọc từ config)"""

    def loanable_value(self, as_of: date):
        """Giá trị được tính vào hạn mức vay= giá thẩm định x LTV"""
        return self.appraise(as_of) * self.ltv_ratio()


class RealEstate(Collateral):
    """Bất động sản (Nhà Đất).

    Thuộc tính (ngoài các thuộc tính của Collateral):
        certificate_no: số giấy chứng nhận quyền sử dụng đất (sô đỏ)
        area_m2: diện tính (m^2), >0
        locationL địa chỉ tài sản
    """

    def __init__(
        self, collateral_id, owner_id, market_value, certificate_no, area_m2: float, location: str
    ):
        super().__init__(collateral_id, owner_id, market_value)
        if not certificate_no.strip():
            raise InvalidCustomerError(f"Số giấy chứng nhận quyền sử dụng đất không được rỗng")
        if not location.strip():
            raise InvalidCustomerError("Địa chỉ tài sản không được để trống")
        self.__certificate_no = certificate_no
        self.area_m2 = area_m2
        self.__location = location

    @property
    def certificate_no(self):
        return self.__certificate_no

    @property
    def area_m2(self):
        return self.__area_m2

    @area_m2.setter
    def area_m2(self, value):
        if value <= 0:
            raise InvalidCustomerError(f"Diện tích đất phải lớn hơn 0: {value}")
        self.__area_m2 = value

    @property
    def location(self):
        return self.__location

    def appraise(self, as_of: date):
        """Giá thẩm định nhà đất= giá thị trường khai báo (không khấu khao)"""
        return self.market_value

    def ltv_ratio(self):
        """Tỷ lệ cho vay tối đa với nhà đất (config: 70%)"""
        return get_decimal("origination", "ltv", "real_estate")

    def to_dict(self):
        return {
            "type": "real_estate",
            "collateral_id": self.collateral_id,
            "owner_id": self.owner_id,
            "market_value": str(self.market_value),
            "certificate_no": self.__certificate_no,
            "area_m2": str(self.__area_m2),
            "location": self.__location,
        }

    @classmethod
    def from_dict(cls, data: dict):
        return cls(
            data["collateral_id"],
            data["owner_id"],
            Decimal(data["market_value"]),
            data["certificate_no"],
            float(data["area_m2"]),
            data["location"],
        )


class Vehicle(Collateral):
    """Phương tiện (ô tô, xe máy). Khấu hao theo năm.

    Thuộc tính (ngoài các thuộc tính của Collateral):
        plate_no: biển số xe.
        manufacture_year: năm sản xuất.
    """

    def __init__(
        self, collateral_id, owner_id, market_value, plate_no: str, manufacture_year: date
    ):
        super().__init__(collateral_id, owner_id, market_value)
        if not plate_no.strip():
            raise InvalidCustomerError("Biển số xe không được để trống")
        if not (1900 <= manufacture_year <= date.today().year):
            raise InvalidCustomerError(" Năm sản xuất không hợp lệ")
        self.__plate_no = plate_no
        self.__manufacture_year = manufacture_year

    @property
    def plate_no(self):
        return self.__plate_no

    @property
    def manufacture_year(self) -> int:
        return self.__manufacture_year

    def appraise(self, as_of: date):
        """Giá thẩm định xe: Khấu hao theo số năm tuổi, không thấp hơn 0"""
        age_years = as_of.year - self.__manufacture_year
        rate = get_decimal("origination", "vehicle_depreciation_per_year")
        factor = Decimal("1") - rate * age_years
        return max(self.market_value * factor, Decimal("0"))

    def ltv_ratio(self):
        """Tỷ lệ cho vay tối đa với xe (config:50%)"""
        return get_decimal("origination", "ltv", "vehicle")

    def to_dict(self):
        return {
            "type": "vehicle",
            "collateral_id": self.collateral_id,
            "owner_id": self.owner_id,
            "market_value": str(self.market_value),
            "plate_no": self.__plate_no,
            "manufacture_year": str(self.__manufacture_year),
        }

    @classmethod
    def from_dict(cls, data: dict):
        return cls(
            data["collateral_id"],
            data["owner_id"],
            Decimal(data["market_value"]),
            data["plate_no"],
            int(data["manufacture_year"]),
        )


class SavingsDeposit(Collateral):
    """Sổ tiết kiệm; market_value là số dư sổ.

    Thuộc tính (ngoài các thuộc tính của Collateral):
        book_no: số sổ tiết kiệm.
        term_months: kỳ hạn gửi (tháng).
    """

    def __init__(self, collateral_id, owner_id, market_value, book_no, term_months):
        super().__init__(collateral_id, owner_id, market_value)
        if not book_no.strip():
            raise InvalidCustomerError(" Số sổ tiết kiệm không được để trống")
        if term_months <= 0:
            raise InvalidCustomerError(" Kỳ hạn gửi phải lớn hơn 0")

        self.__book_no = book_no
        self.__term_months = term_months

    @property
    def book_no(self):
        return self.__book_no

    @property
    def term_months(self):
        return self.__term_months

    def appraise(self, as_of):
        """Giá thẩm định sổ tiết kiệm= số dư sổ"""
        return self.market_value

    def ltv_ratio(self):
        "tỷ lệ cho vay tối đa với sổ tiết kiệm (config:90%)"
        return get_decimal("origination", "ltv", "savings_deposit")

    def to_dict(self):
        return {
            "type": "savings_deposit",
            "collateral_id": self.collateral_id,
            "owner_id": self.owner_id,
            "market_value": str(self.market_value),
            "book_no": self.__book_no,
            "term_months": str(self.__term_months),
        }

    @classmethod
    def from_dict(cls, data: dict):
        return cls(
            data["collateral_id"],
            data["owner_id"],
            Decimal(data["market_value"]),
            data["book_no"],
            int(data["term_months"]),
        )


def collateral_from_dict(data: dict):
    """Đọc khóa 'type' để dựng dúng lớp con"""

    if data["type"] == "real_estate":
        return RealEstate.from_dict(data)
    if data["type"] == "vehicle":
        return Vehicle.from_dict(data)
    if data["type"] == "savings_deposit":
        return SavingsDeposit.from_dict(data)
    else:
        raise ValueError(f"Loại tài sản thế chấp không hợp lệ: {data['type']}")
