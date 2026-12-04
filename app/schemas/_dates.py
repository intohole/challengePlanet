from __future__ import annotations

from datetime import datetime


def ensure_date_str(value: str) -> str:
    if value:
        try:
            datetime.strptime(value, "%Y-%m-%d")
        except ValueError as e:
            raise ValueError("日期格式应为 YYYY-MM-DD") from e
    return value
