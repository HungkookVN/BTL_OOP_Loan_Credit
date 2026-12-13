"""Sản phẩm vay sinh viên – demo mở rộng mẫu Factory Method."""

from decimal import Decimal

from app.domain.servicing.product import LoanProduct


class StudentLoanProduct(LoanProduct):
    """Vay sinh viên: lãi suất ưu đãi, không cần tài sản thế chấp.

    Demo mở rộng Factory Method: thêm loại vay mới chỉ bằng cách viết lớp này rồi đăng ký vào
    LoanFactory (factory.register(LoanType.STUDENT, StudentLoanProduct, BulletMethod)), không
    sửa create_product() hay LoanService. Lãi suất niêm yết và kỳ hạn tối đa đọc từ
    config.json, mục servicing.products.student.

    Thuộc tính: như LoanProduct (name, annual_rate, max_term_months).
    """

    NAME = "Vay sinh viên"

    def __init__(self, annual_rate: Decimal, max_term_months: int) -> None:
        super().__init__(self.NAME, annual_rate, max_term_months)

    def requires_collateral(self) -> bool:
        return False
