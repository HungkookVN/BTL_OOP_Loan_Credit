"""Nhà máy tạo sản phẩm vay và phương thức trả nợ – mẫu Factory Method."""

from app.config import get_decimal, get_int
from app.domain.common.enums import LoanType
from app.domain.common.exceptions import EntityNotFoundError
from app.domain.servicing.product import ConsumerLoanProduct, LoanProduct, MortgageLoanProduct
from app.domain.servicing.repayment_method import (
    AnnuityMethod,
    EqualPrincipalMethod,
    RepaymentMethod,
)


class LoanFactory:
    """Tạo đúng sản phẩm vay và đúng phương thức trả nợ cho từng loại vay.

    Vai trò trong mẫu Factory Method:
        - Creator: LoanFactory, với hai phương thức tạo create_product() và
          create_repayment_method(). Nhờ đó service không phải rải if/else theo loại vay.
        - Product: LoanProduct và RepaymentMethod.
        - Concrete Product: ConsumerLoanProduct, MortgageLoanProduct, AnnuityMethod,
          EqualPrincipalMethod.

    Thuộc tính:
        registry: bảng đăng ký loại vay → (lớp sản phẩm, lớp phương thức trả nợ). Thêm loại vay
            mới chỉ cần gọi register(), không sửa các phương thức tạo.

    Lãi suất niêm yết và kỳ hạn tối đa của sản phẩm đọc từ config.json, mục
    servicing.products.<giá trị của LoanType>.
    """

    def __init__(self) -> None:
        self.__registry: dict[LoanType, tuple[type[LoanProduct], type[RepaymentMethod]]] = {
            LoanType.CONSUMER: (ConsumerLoanProduct, AnnuityMethod),
            LoanType.MORTGAGE: (MortgageLoanProduct, EqualPrincipalMethod),
        }

    def register(
        self,
        loan_type: LoanType,
        product_class: type[LoanProduct],
        method_class: type[RepaymentMethod],
    ) -> None:
        """Đăng ký (hoặc thay) cách tạo sản phẩm và phương thức trả nợ cho một loại vay."""
        self.__registry[loan_type] = (product_class, method_class)

    def create_product(self, loan_type: LoanType | str) -> LoanProduct:
        """Tạo sản phẩm vay cho `loan_type` (nhận LoanType hoặc giá trị chuỗi của nó).

        Raises:
            EntityNotFoundError: loại vay chưa được đăng ký.
        """
        key = self.__resolve(loan_type)
        product_class, _ = self.__registry[key]
        return product_class(
            annual_rate=get_decimal("servicing", "products", key.value, "annual_rate"),
            max_term_months=get_int("servicing", "products", key.value, "max_term_months"),
        )

    def create_repayment_method(self, loan_type: LoanType | str) -> RepaymentMethod:
        """Tạo phương thức trả nợ mặc định của `loan_type`.

        Raises:
            EntityNotFoundError: loại vay chưa được đăng ký.
        """
        key = self.__resolve(loan_type)
        _, method_class = self.__registry[key]
        return method_class()

    def __resolve(self, loan_type: LoanType | str) -> LoanType:
        try:
            key = loan_type if isinstance(loan_type, LoanType) else LoanType(loan_type)
        except ValueError:
            raise EntityNotFoundError(f"Không có loại vay {loan_type!r}") from None
        if key not in self.__registry:
            raise EntityNotFoundError(f"Loại vay {key.value!r} chưa được đăng ký trong LoanFactory")
        return key
