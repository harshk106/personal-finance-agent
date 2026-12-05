"""The only place financial totals are computed.

Conventions (docs/EVALUATION.md): fees are expenses, transfers count as neither income nor
expense, refunds reduce expense in their category in the month received.
"""

import uuid
from dataclasses import dataclass
from decimal import Decimal

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.models import Category, Transaction
from app.services.periods import month_bounds

_ZERO = Decimal("0.00")
_EXPENSE = case(
    (Transaction.transaction_type.in_(("EXPENSE", "FEE")), Transaction.amount),
    (Transaction.transaction_type == "REFUND", -Transaction.amount),
    else_=_ZERO,
)
_INCOME = case((Transaction.transaction_type == "INCOME", Transaction.amount), else_=_ZERO)


@dataclass(frozen=True)
class MonthTotals:
    month: str
    income: Decimal
    expense: Decimal
    savings: Decimal


@dataclass(frozen=True)
class CategoryTotal:
    category_id: uuid.UUID | None
    name: str
    amount: Decimal


def monthly_totals(db: Session, user_id: uuid.UUID, limit: int = 12) -> list[MonthTotals]:
    """The most recent months that have transactions, oldest first."""
    month = func.to_char(Transaction.transaction_date, "YYYY-MM").label("month")
    rows = db.execute(
        select(month, func.sum(_INCOME), func.sum(_EXPENSE))
        .where(Transaction.user_id == user_id)
        .group_by(month)
        .order_by(month.desc())
        .limit(limit)
    ).all()
    return [MonthTotals(m, income, spent, income - spent) for m, income, spent in reversed(rows)]


def category_totals(db: Session, user_id: uuid.UUID, month: str) -> list[CategoryTotal]:
    """Net expense per category for one month, largest first."""
    start, end = month_bounds(month)
    total = func.sum(_EXPENSE)
    rows = db.execute(
        select(Transaction.category_id, Category.name, total)
        .outerjoin(Category, Category.id == Transaction.category_id)
        .where(
            Transaction.user_id == user_id,
            Transaction.transaction_date >= start,
            Transaction.transaction_date < end,
            Transaction.transaction_type.in_(("EXPENSE", "FEE", "REFUND")),
        )
        .group_by(Transaction.category_id, Category.name)
        .order_by(total.desc(), Category.name)
    ).all()
    return [CategoryTotal(key, name or "Uncategorised", amount) for key, name, amount in rows]
