"""Expenses the user adds by hand, and matching them with statement rows that arrive later."""

import hashlib
import uuid
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ingestion.fingerprint import normalise_text
from app.models import Category, Transaction
from app.services import accounts, audit, categories, payees
from app.services.categorisation import classify
from app.services.errors import Invalid, NotFound
from app.services.transactions import type_for

_ACCOUNT_FOR: dict[str, accounts.Source] = {"BANK": "BANK", "CASH": "BANK", "CARD": "CREDIT_CARD"}
_WINDOW = timedelta(days=2)
_MAX_MATCHES = 50


def add_expense(
    db: Session,
    user_id: uuid.UUID,
    *,
    amount: Decimal,
    what: str,
    spent_on: date,
    category_id: uuid.UUID | None,
    paid_with: str,
    from_withdrawn_cash: bool,
) -> tuple[Transaction, str | None, bool]:
    """Record one expense. Returns the row, its category name and whether it is on a card."""
    if spent_on > date.today() + timedelta(days=1):
        raise Invalid("The date cannot be in the future")
    account = accounts.default_account(db, user_id, _ACCOUNT_FOR[paid_with])
    category = categories.get_category(db, user_id, category_id) if category_id else None
    if category is not None and category.category_type != "EXPENSE":
        raise Invalid("Choose a spending category")
    source = "USER" if category else None
    if category is None:
        found = classify(what, "DEBIT", account.account_type)
        names = select(Category).where(Category.user_id.is_(None), Category.name == found.category)
        if found.transaction_type in ("EXPENSE", "FEE") and found.category:
            category = db.scalar(names)
        if mine := payees.chosen(db, user_id).get((payees.payee_key(what), "DEBIT")):
            category = mine if mine.category_type == "EXPENSE" else category
        source = "RULE" if category else None
    row = Transaction(
        user_id=user_id,
        account_id=account.id,
        import_id=None,
        category_id=category.id if category else None,
        transaction_date=spent_on,
        amount=amount.quantize(Decimal("0.01")),
        currency=account.currency,
        direction="DEBIT",
        transaction_type=type_for("DEBIT", category),
        raw_description=what,
        description=normalise_text(what),
        # Nothing to deduplicate against, so each entry gets its own identity.
        fingerprint=hashlib.sha256(uuid.uuid4().bytes).hexdigest(),
        categorisation_source=source,
        paid_from_cash=paid_with == "CASH" and from_withdrawn_cash,
    )
    db.add(row)
    db.flush()
    audit.record(db, user_id, "expense.add", "transaction", row.id, {"paid_with": paid_with})
    db.commit()
    db.refresh(row)
    return row, category.name if category else None, account.account_type == "CREDIT_CARD"


def delete_expense(db: Session, user_id: uuid.UUID, transaction_id: uuid.UUID) -> None:
    row = db.scalar(
        select(Transaction).where(
            Transaction.id == transaction_id,
            Transaction.user_id == user_id,
            Transaction.import_id.is_(None),
        )
    )
    if row is None:
        raise NotFound("Expense not found")
    db.delete(row)
    audit.record(db, user_id, "expense.delete", "transaction", transaction_id)
    db.commit()


@dataclass(frozen=True)
class Match:
    expense: Transaction
    statement: Transaction
    expense_category: str | None
    statement_category: str | None


def _name(db: Session, category_id: uuid.UUID | None) -> str | None:
    return (
        db.scalar(select(Category.name).where(Category.id == category_id)) if category_id else None
    )


def find_matches(db: Session, user_id: uuid.UUID) -> list[Match]:
    """Hand-added expenses that look like a statement row: same amount, within two days."""
    mine = db.scalars(
        select(Transaction)
        .where(
            Transaction.user_id == user_id,
            Transaction.import_id.is_(None),
            Transaction.direction == "DEBIT",
            Transaction.paid_from_cash.is_(False),
            Transaction.match_dismissed.is_(False),
        )
        .order_by(Transaction.transaction_date, Transaction.id)
        .limit(_MAX_MATCHES)
    ).all()
    taken: set[uuid.UUID] = set()
    found = []
    for entry in mine:
        candidates = db.scalars(
            select(Transaction).where(
                Transaction.user_id == user_id,
                Transaction.import_id.is_not(None),
                Transaction.direction == "DEBIT",
                Transaction.merged_with_entry.is_(False),
                Transaction.amount == entry.amount,
                Transaction.transaction_date.between(
                    entry.transaction_date - _WINDOW, entry.transaction_date + _WINDOW
                ),
            )
        ).all()
        usable = [c for c in candidates if c.id not in taken]
        if usable:
            best = min(
                usable,
                key=lambda c: (abs((c.transaction_date - entry.transaction_date).days), c.id),
            )
            taken.add(best.id)
            found.append(
                Match(entry, best, _name(db, entry.category_id), _name(db, best.category_id))
            )
    return found


def merge(db: Session, user_id: uuid.UUID, expense_id: uuid.UUID, statement_id: uuid.UUID) -> None:
    """Count the payment once: the statement row keeps the expense's category and note."""
    pair = {
        m.expense.id: m for m in find_matches(db, user_id) if m.statement.id == statement_id
    }.get(expense_id)
    if pair is None:
        raise NotFound("These two no longer look like the same payment")
    entry, statement = pair.expense, pair.statement
    if entry.category_id:
        category = categories.get_category(db, user_id, entry.category_id)
        statement.category_id = category.id
        statement.transaction_type = type_for(statement.direction, category)
        statement.categorisation_source = "USER"
    statement.description = entry.raw_description
    statement.merged_with_entry = True
    db.delete(entry)
    audit.record(db, user_id, "expense.merge", "transaction", statement.id)
    db.commit()


def dismiss(db: Session, user_id: uuid.UUID, expense_id: uuid.UUID) -> None:
    row = db.scalar(
        select(Transaction).where(
            Transaction.id == expense_id,
            Transaction.user_id == user_id,
            Transaction.import_id.is_(None),
        )
    )
    if row is None:
        raise NotFound("Expense not found")
    row.match_dismissed = True
    audit.record(db, user_id, "expense.not_matched", "transaction", expense_id)
    db.commit()
