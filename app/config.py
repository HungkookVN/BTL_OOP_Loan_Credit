"""Đọc cấu hình từ config/config.json"""


import json
import sys
from decimal import Decimal
from pathlib import Path


_cache: dict | None = None


def base_dir()-> Path:
    """Thư mục gốc của chương trình"""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent
    return Path(__file__).resolve().parent.parent


def load_config() -> dict:
    """Đọc config.json một lần rồi lưu vào _cache; các lần gọi sau trả về _cache."""
    global _cache
    if _cache is not None:
        return _cache
    with open(base_dir() / "config" / "config.json", encoding="utf-8") as f:
        _cache = json.load(f)
    return _cache


def _get(*keys: str):
    """Lấy giá trị thô theo chuỗi khóa lồng nhau, ví dụ _get("origination", "ltv", "vehicle")."""
    value = load_config()
    for key in keys:
        value = value[key]
    return value


def get_decimal(*keys: str)-> Decimal:
    """Lấy giá trị dạng Decimal, ví dụ get_decimal("origination", "max_dti") -> Decimal("0.60")."""
    return Decimal(str(_get(*keys)))


def get_int(*keys: str)-> int:
    """Lấy giá trị dạng int, ví dụ get_int("servicing", "bad_debt_days") -> 90."""
    return int(_get(*keys))


def data_path(file_key: str)-> Path:
    """Đường dẫn file dữ liệu, ví dụ data_path("loans") -> <base>/data/loans.json."""
    folder = _get("data_dir")
    filename = _get("files", file_key)
    return base_dir() / folder / filename
