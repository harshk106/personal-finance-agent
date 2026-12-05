import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Category, Transaction
from app.services import audit, categories
from app.services.categorisation import FEES_CATEGORY
from app.services.errors import Invalid, NotFound
from app.services.periods import month_bounds


def list_transactions(
    db: Session, user_id: uuid.UUID, month: str | None, limit: int, offset: int
) -> tuple[list[tuple[Transaction, str | None]], int]:
    filters = [Transaction.user_id == user_id]
    if month:
        start, end = month_bounds(month)
        filters += [Transaction.transaction_date >= start, Transaction.transaction_date < end]
    total = db.scalar(select(func.count()).select_from(Transaction).where(*filters))
    rows = db.execute(
        select(Transaction, Category.name)
        .outerjoin(Category, Category.id == Transaction.category_id)
        .where(*filters)
        .order_by(Transaction.transaction_date.desc(), Transaction.id)
        .limit(limit)
        .offset(offset)
    ).all()
    return [(row[0], row[1]) for row in rows], total


def set_category(
    db: Session, user_id: uuid.UUID, transaction_id: uuid.UUID, category_id: uuid.UUID | None
) -> tuple[Transaction, str | None]:
    """Apply the user's choice. The category decides how the amount counts in totals."""
    row = db.scalar(
        select(Transaction).where(Transaction.id == transaction_id, Transaction.user_id == user_id)
    )
    if row is None:
        raise NotFound("Transaction not found")
    category = categories.get_category(db, user_id, category_id) if category_id else None
    row.transaction_type = _type_for(row.direction, category)
    row.category_id = category.id if category else None
    row.categorisation_source = "USER"
    audit.record(db, user_id, "transaction.categorise", "transaction", row.id)
    db.commit()
    db.refresh(row)
    return row, category.name if category else None


def _type_for(direction: str, category: Category | None) -> str:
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
