"""Reporting periods. A financial year runs April to March and is named by its starting year."""

from datetime import date


def month_bounds(month: str) -> tuple[date, date]:
    """`YYYY-MM` to [first day, first day of the next month)."""
    year, number = (int(part) for part in month.split("-"))
    following = date(year + number // 12, number % 12 + 1, 1)
    return date(year, number, 1), following


def financial_year_bounds(year: int) -> tuple[date, date]:
    return date(year, 4, 1), date(year + 1, 4, 1)


def period_bounds(month: str | None, financial_year: int | None) -> tuple[date, date] | None:
    """None means all time."""
    if month:
        return month_bounds(month)
    if financial_year:
        return financial_year_bounds(financial_year)
    return None


# Pay received from this day of a month onwards is for the following month, for those paid so.
MONTH_END_PAY_FROM = 20


def next_month(first: date) -> date:
    return date(first.year + first.month // 12, first.month % 12 + 1, 1)
