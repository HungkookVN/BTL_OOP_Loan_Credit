"""Hàm kiểm tra dữ liệu dùng chung trong Phân hệ 2."""

import re


def check_id(value: str, prefix: str, name: str) -> str:
    """Mã định danh phải có dạng tiền tố + 4 chữ số, ví dụ KV0001.

    Raises:
        ValueError: mã sai kiểu hoặc sai định dạng.
    """
    if not isinstance(value, str) or not re.fullmatch(prefix + r"\d{4}", value):
        raise ValueError(f"{name} phải có dạng {prefix}xxxx (4 chữ số), nhận được {value!r}")
    return value
