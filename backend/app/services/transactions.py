import uuid
from dataclasses import dataclass
from typing import Literal

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models import Category, Transaction
from app.services import audit, categories, payees
from app.services.categorisation import FEES_CATEGORY
from app.services.errors import Invalid, NotFound
from app.services.filters import SPENDING_TYPES, View, in_view, on_card, owned_in_period


@dataclass(frozen=True)
class Listing:
    month: str | None = None
    financial_year: int | None = None
    view: View = "all"
    direction: Literal["CREDIT", "DEBIT"] | None = None
    category: uuid.UUID | Literal["none"] | None = None
    search: str | None = None


Row = tuple[Transaction, str | None, bool]


def list_transactions(
    db: Session, user_id: uuid.UUID, wanted: Listing, limit: int, offset: int
) -> tuple[list[Row], int]:
    """Rows of (transaction, category name, paid by credit card), newest first."""
    conditions = owned_in_period(user_id, wanted.month, wanted.financial_year)
    conditions.append(in_view(user_id, wanted.view))
    if wanted.direction:
        conditions.append(Transaction.direction == wanted.direction)
    if wanted.category:
        # Choosing a category follows the spending chart, so transfers and income are left out.
        conditions.append(Transaction.transaction_type.in_(SPENDING_TYPES))
        conditions.append(
            Transaction.category_id.is_(None)
            if wanted.category == "none"
            else Transaction.category_id == wanted.category
        )
    if wanted.search:
        named = select(Category.id).where(Category.name.icontains(wanted.search, autoescape=True))
        conditions.append(
            or_(
                Transaction.raw_description.icontains(wanted.search, autoescape=True),
                Transaction.category_id.in_(named),
            )
        )
    total = db.scalar(select(func.count()).select_from(Transaction).where(*conditions))
    rows = db.execute(
        select(Transaction, Category.name, on_card(user_id))
        .outerjoin(Category, Category.id == Transaction.category_id)
        .where(*conditions)
        .order_by(Transaction.transaction_date.desc(), Transaction.id)
        .limit(limit)
        .offset(offset)
    ).all()
    return [(row[0], row[1], row[2]) for row in rows], total


@dataclass(frozen=True)
class Categorised:
    row: Row
    payee: str | None
    also_updated: int


def set_category(
    db: Session,
    user_id: uuid.UUID,
    transaction_id: uuid.UUID,
    category_id: uuid.UUID | None,
    remember: bool,
) -> Categorised:
    """Apply the user's choice. The category decides how the amount counts in totals.

    With `remember`, the same category also goes to this payee's other transactions that the user
    has not set by hand, and to ones imported later.
    """
    row = db.scalar(
        select(Transaction).where(Transaction.id == transaction_id, Transaction.user_id == user_id)
    )
    if row is None:
        raise NotFound("Transaction not found")
    category = categories.get_category(db, user_id, category_id) if category_id else None
    row.transaction_type = type_for(row.direction, category)
    row.category_id = category.id if category else None
    row.categorisation_source = "USER"
    key = payees.payee_key(row.raw_description) if remember else None
    updated = 0
    if key and category:
        payees.remember(db, user_id, key, row.direction, category.id)
        updated = _apply_to_payee(db, user_id, row, key, category)
    elif key:
        payees.forget_key(db, user_id, key, row.direction)
    audit.record(
        db, user_id, "transaction.categorise", "transaction", row.id, {"also_updated": updated}
    )
    db.commit()
    db.refresh(row)
    card = db.scalar(select(on_card(user_id)).where(Transaction.id == row.id))
    name = category.name if category else None
    return Categorised((row, name, card), key if category else None, updated)


def _apply_to_payee(
    db: Session, user_id: uuid.UUID, source: Transaction, key: str, category: Category
) -> int:
    others = db.scalars(
        select(Transaction).where(
            Transaction.user_id == user_id,
            Transaction.id != source.id,
            Transaction.direction == source.direction,
            Transaction.categorisation_source.is_distinct_from("USER"),
        )
    )
    updated = 0
    for other in others:
        if other.category_id != category.id and payees.payee_key(other.raw_description) == key:
            other.category_id = category.id
            other.transaction_type = type_for(other.direction, category)
            other.categorisation_source = "RULE"
            updated += 1
    return updated


def type_for(direction: str, category: Category | None) -> str:
    money_out = direction == "DEBIT"
    if category is None:
        return "EXPENSE" if money_out else "INCOME"
    if category.category_type == "TRANSFER":
        return "TRANSFER"
    if category.category_type == "INCOME":
        if money_out:
            raise Invalid("Money going out cannot be put in an income category")
        return "INCOME"
    if not money_out:
        return "REFUND"
    return "FEE" if category.name == FEES_CATEGORY else "EXPENSE"
