"""Uncategorised transactions, grouped by who they were with, so one choice sorts a whole group."""

import uuid
from dataclasses import dataclass, field
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Transaction
from app.services import payees, transactions
from app.services.errors import Invalid
from app.services.filters import owned_in_period

MAX_IDS_PER_GROUP = 200


@dataclass
class Group:
    key: str
    direction: str
    count: int = 0
    total: Decimal = Decimal("0")
    transaction_ids: list[uuid.UUID] = field(default_factory=list)
    samples: list[str] = field(default_factory=list)


def groups(
    db: Session, user_id: uuid.UUID, month: str | None, financial_year: int | None
) -> list[Group]:
    """Groups of uncategorised transactions in a period, the biggest total first."""
    rows = db.scalars(
        select(Transaction)
        .where(
            *owned_in_period(user_id, month, financial_year),
            Transaction.category_id.is_(None),
            Transaction.paid_from_cash.is_(False),
        )
        .order_by(Transaction.transaction_date.desc(), Transaction.id)
    )
    found: dict[tuple[str, str], Group] = {}
    for row in rows:
        # Without a recognisable payee, only identical descriptions are grouped.
        key = payees.payee_key(row.raw_description) or " ".join(row.raw_description.lower().split())
        group = found.setdefault((key, row.direction), Group(key, row.direction))
        group.count += 1
        group.total += row.amount
        if len(group.transaction_ids) < MAX_IDS_PER_GROUP:
            group.transaction_ids.append(row.id)
        if len(group.samples) < 2 and row.raw_description not in group.samples:
            group.samples.append(row.raw_description)
    return sorted(found.values(), key=lambda group: (-group.total, group.key))


def apply(
    db: Session, user_id: uuid.UUID, transaction_ids: list[uuid.UUID], category_id: uuid.UUID
) -> int:
    """Give a group its category. Returns how many transactions now have it.

    The first choice is remembered for the payee, which also sorts the group's other rows and
    future imports. Rows the user has already set by hand are left alone.
    """
    if not transaction_ids or len(transaction_ids) > MAX_IDS_PER_GROUP:
        raise Invalid("Choose between 1 and 200 transactions")
    for transaction_id in dict.fromkeys(transaction_ids):
        current = db.scalar(
            select(Transaction).where(
                Transaction.id == transaction_id, Transaction.user_id == user_id
            )
        )
        if current is None:
            continue
        if current.category_id is None:
            transactions.set_category(db, user_id, transaction_id, category_id, True)
    return db.scalar(
        select(func.count())
        .select_from(Transaction)
        .where(
            Transaction.user_id == user_id,
            Transaction.id.in_(transaction_ids),
            Transaction.category_id == category_id,
        )
    )
