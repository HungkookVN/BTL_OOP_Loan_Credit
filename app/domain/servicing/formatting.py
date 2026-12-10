"""Hàm định dạng dùng chung trong Phân hệ 2 (cho thông báo lỗi)."""

from decimal import Decimal


def format_money(value: Decimal) -> str:
    """Định dạng tiền kiểu Việt Nam, ví dụ Decimal("8884879") -> "8.884.879"."""
    return f"{value:,.0f}".replace(",", ".")
