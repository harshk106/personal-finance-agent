"""The only place financial totals are computed.

Conventions (docs/EVALUATION.md): fees are expenses, transfers count as neither income nor
expense, refunds reduce expense in their category in the month received.

A month's salary is what its statements show as salary, or else the in-hand salary the user
entered, if that still applies. For a user paid at month end, salary received from the 20th
onwards belongs to the following month. Saved is salary less expense; left is what remains of
that after investing.
"""

import uuid
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Literal

from sqlalchemy import ColumnElement, case, func, select
from sqlalchemy.orm import Session

from app.models import Category, Transaction
from app.services.filters import (
    SPENDING_TYPES,
    VIEWS,
    card_bill_from_bank,
    in_view,
    invested,
    on_card,
    owned_in_period,
    salary,
)
from app.services.periods import MONTH_END_PAY_FROM, month_bounds, next_month, period_bounds
from app.services.profile import Profile, get_profile

_ZERO = Decimal("0.00")
SalarySource = Literal["statement", "entered", "mixed"]
_EXPENSE = case(
    # Cash taken out of an ATM was counted as spending when it was withdrawn.
    (Transaction.paid_from_cash, _ZERO),
    (Transaction.transaction_type.in_(("EXPENSE", "FEE")), Transaction.amount),
    (Transaction.transaction_type == "REFUND", -Transaction.amount),
    else_=_ZERO,
)
_INCOME = case((Transaction.transaction_type == "INCOME", Transaction.amount), else_=_ZERO)


def _invested() -> ColumnElement[Decimal]:
    """Money put into investments, less money taken back out."""
    signed = case((Transaction.direction == "DEBIT", Transaction.amount), else_=-Transaction.amount)
    return case((invested(), signed), else_=_ZERO)


def _total(expression: ColumnElement) -> ColumnElement[Decimal]:
    return func.coalesce(func.sum(expression), _ZERO)


@dataclass(frozen=True)
class MonthTotals:
    month: str
    income: Decimal
    expense: Decimal
    savings: Decimal
    invested: Decimal
    salary: Decimal | None
    salary_source: SalarySource | None
    salary_paid_on: date | None
    left: Decimal | None


@dataclass(frozen=True)
class Upcoming:
    """Months still to come in which the entered salary is expected."""

    months: list[str]
    salary: Decimal | None
    total: Decimal | None


@dataclass(frozen=True)
class Summary:
    income: Decimal
    expense: Decimal
    savings: Decimal
    invested: Decimal
    card_expense: Decimal
    other_expense: Decimal
    card_bills_paid: Decimal
    cash_logged: Decimal
    months_with_data: int
    counts: dict[str, int]
    salary_received: Decimal
    other_income: Decimal
    monthly_salary: Decimal | None
    # The salaries of the months in the period; None when no month has one.
    salary: Decimal | None
    salary_source: SalarySource | None
    # When the salary arrived. Only for a single month.
    salary_paid_on: date | None
    months_without_salary: int
    saved: Decimal | None
    left: Decimal | None
    # Whole percentages of salary.
    spent_share: int | None
    invested_share: int | None
    left_share: int | None


@dataclass(frozen=True)
class CategoryTotal:
    category_id: uuid.UUID | None
    name: str
    amount: Decimal
    # Whole percentage of the period's salary, or of its expense when there is no salary.
    share: int | None


def _share(part: Decimal, whole: Decimal | None) -> int | None:
    if whole is None or whole <= 0:
        return None
    return int((part * 100 / whole).quantize(Decimal(1), ROUND_HALF_UP))


def _entered_for(profile: Profile, month: str) -> Decimal | None:
    if profile.salary_until and month > profile.salary_until:
        return None
    return profile.monthly_salary


def _salary_paid(
    db: Session, user_id: uuid.UUID, profile: Profile
) -> dict[str, tuple[Decimal, date]]:
    """Salary from statements by the month it is for: the amount and the latest payment date."""
    day = Transaction.transaction_date
    if profile.salary_next_month:
        # Adding twelve days takes any day from the 20th into the next month, and no further.
        late = func.extract("day", day) >= MONTH_END_PAY_FROM
        day = case((late, day + 12), else_=day)
    month = func.to_char(day, "YYYY-MM").label("month")
    rows = db.execute(
        select(month, func.sum(Transaction.amount), func.max(Transaction.transaction_date))
        .where(Transaction.user_id == user_id, salary())
        .group_by(month)
    ).all()
    return {name: (amount, paid_on) for name, amount, paid_on in rows}


def _months(
    db: Session,
    user_id: uuid.UUID,
    month: str | None = None,
    financial_year: int | None = None,
    limit: int | None = None,
) -> list[MonthTotals]:
    """Months of a period that have transactions or a salary counted to them, oldest first."""
    profile = get_profile(db, user_id)
    calendar = func.to_char(Transaction.transaction_date, "YYYY-MM").label("month")
    rows = db.execute(
        select(calendar, _total(_INCOME), _total(_EXPENSE), _total(_invested()))
        .where(*owned_in_period(user_id, month, financial_year))
        .group_by(calendar)
    ).all()
    spending = {name: figures for name, *figures in rows}
    paid = _salary_paid(db, user_id, profile)
    if bounds := period_bounds(month, financial_year):
        paid = {k: v for k, v in paid.items() if bounds[0] <= month_bounds(k)[0] < bounds[1]}
    names = sorted(spending.keys() | paid.keys())
    result = []
    for name in names[-limit:] if limit else names:
        income, spent, put = spending.get(name, (_ZERO, _ZERO, _ZERO))
        received, paid_on = paid.get(name, (None, None))
        amount = received if received is not None else _entered_for(profile, name)
        source = None
        if amount is not None:
            source = "statement" if received is not None else "entered"
        result.append(
            MonthTotals(
                month=name,
                income=income,
                expense=spent,
                savings=income - spent,
                invested=put,
                salary=amount,
                salary_source=source,
                salary_paid_on=paid_on,
                left=None if amount is None else amount - spent - put,
            )
        )
    return result


def monthly_totals(db: Session, user_id: uuid.UUID, limit: int = 120) -> list[MonthTotals]:
    """The most recent months that have transactions or salary, oldest first."""
    return _months(db, user_id, limit=limit)


def upcoming_salary(db: Session, user_id: uuid.UUID, today: date) -> Upcoming:
    """From this month to the month the entered salary holds until, less months with figures."""
    profile = get_profile(db, user_id)
    amount = profile.monthly_salary
    if amount is None or profile.salary_until is None:
        return Upcoming([], amount, None)
    known = {m.month for m in _months(db, user_id)}
    months: list[str] = []
    first = today.replace(day=1)
    while f"{first:%Y-%m}" <= profile.salary_until and len(months) < 24:
        if f"{first:%Y-%m}" not in known:
            months.append(f"{first:%Y-%m}")
        first = next_month(first)
    return Upcoming(months, amount, amount * len(months))


def summary(
    db: Session, user_id: uuid.UUID, month: str | None, financial_year: int | None
) -> Summary:
    period = owned_in_period(user_id, month, financial_year)
    card = case((on_card(user_id), _EXPENSE), else_=_ZERO)
    bills = case((card_bill_from_bank(user_id), Transaction.amount), else_=_ZERO)
    cash = case((Transaction.paid_from_cash, Transaction.amount), else_=_ZERO)
    months = func.count(func.distinct(func.to_char(Transaction.transaction_date, "YYYY-MM")))
    paid_salary = case((salary(), Transaction.amount), else_=_ZERO)
    counts = [func.count().filter(in_view(user_id, view)) for view in VIEWS]
    row = db.execute(
        select(
            _total(_INCOME),
            _total(_EXPENSE),
            _total(_invested()),
            _total(card),
            _total(bills),
            _total(cash),
            months,
            _total(paid_salary),
            *counts,
        )
        .select_from(Transaction)
        .where(*period)
    ).one()
    income, expense, put, on_cards, paid, cash_spent, with_data, received, *by_view = row
    entered = get_profile(db, user_id).monthly_salary
    by_month = _months(db, user_id, month, financial_year)
    salaried = [m for m in by_month if m.salary is not None]
    total_salary = sum((m.salary for m in salaried), _ZERO) if salaried else None
    sources = {m.salary_source for m in salaried}
    saved = None if total_salary is None else total_salary - expense
    left = None if saved is None else saved - put
    return Summary(
        income=income,
        expense=expense,
        savings=income - expense,
        invested=put,
        card_expense=on_cards,
        other_expense=expense - on_cards,
        card_bills_paid=paid,
        cash_logged=cash_spent,
        months_with_data=with_data,
        counts=dict(zip(VIEWS, by_view, strict=True)),
        salary_received=received,
        other_income=income - received,
        monthly_salary=entered,
        salary=total_salary,
        salary_source=(sources.pop() if len(sources) == 1 else "mixed") if sources else None,
        salary_paid_on=by_month[0].salary_paid_on if month and by_month else None,
        months_without_salary=len(by_month) - len(salaried),
        saved=saved,
        left=left,
        spent_share=_share(expense, total_salary),
        invested_share=_share(put, total_salary),
        left_share=None if left is None else _share(left, total_salary),
    )


def category_totals(
    db: Session, user_id: uuid.UUID, month: str | None, financial_year: int | None
) -> list[CategoryTotal]:
    """Net expense per category for a period, largest first."""
    total = func.sum(_EXPENSE)
    rows = db.execute(
        select(Transaction.category_id, Category.name, total)
        .outerjoin(Category, Category.id == Transaction.category_id)
        .where(
            *owned_in_period(user_id, month, financial_year),
            Transaction.transaction_type.in_(SPENDING_TYPES),
            Transaction.paid_from_cash.is_(False),
        )
        .group_by(Transaction.category_id, Category.name)
        .order_by(total.desc(), Category.name)
    ).all()
    figures = summary(db, user_id, month, financial_year)
    base = figures.salary if figures.salary is not None else figures.expense
    return [
        CategoryTotal(key, name or "Uncategorised", amount, _share(amount, base))
        for key, name, amount in rows
    ]


@dataclass(frozen=True)
class FlowPart:
    """Where part of the salary went. `kind` is spending, invested, left or overspent."""

    kind: str
    name: str
    amount: Decimal
    share: int | None = None
    category_id: uuid.UUID | None = None


@dataclass(frozen=True)
class Flow:
    salary: Decimal | None
    parts: list[FlowPart]


def flow(
    db: Session, user_id: uuid.UUID, month: str | None, financial_year: int | None, top: int = 6
) -> Flow:
    """Salary in; the biggest spending categories, investments and what was left, out."""
    figures = summary(db, user_id, month, financial_year)
    spending = [t for t in category_totals(db, user_id, month, financial_year) if t.amount > 0]
    parts = [FlowPart("spending", t.name, t.amount, t.share, t.category_id) for t in spending[:top]]
    rest = spending[top:]
    base = figures.salary if figures.salary is not None else figures.expense
    if rest:
        other = sum((t.amount for t in rest), Decimal(0))
        parts.append(FlowPart("spending", "Other categories", other, _share(other, base)))
    if figures.invested > 0:
        parts.append(
            FlowPart("invested", "Invested", figures.invested, _share(figures.invested, base))
        )
    if figures.left is not None:
        kind = "left" if figures.left >= 0 else "overspent"
        name = "Left over" if kind == "left" else "Overspent"
        parts.append(FlowPart(kind, name, abs(figures.left), _share(abs(figures.left), base)))
    return Flow(figures.salary, parts)
