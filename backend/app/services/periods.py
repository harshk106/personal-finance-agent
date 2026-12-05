from datetime import date


def month_bounds(month: str) -> tuple[date, date]:
    """`YYYY-MM` to [first day, first day of the next month)."""
    year, number = (int(part) for part in month.split("-"))
    following = date(year + number // 12, number % 12 + 1, 1)
    return date(year, number, 1), following
