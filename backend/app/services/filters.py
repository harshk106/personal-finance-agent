"""SQL conditions shared by the transaction list and the totals, so the two always agree."""

import uuid
from typing import Literal

from sqlalchemy import ColumnElement, and_, or_, select, true

from app.models import Category, FinancialAccount, Transaction
from app.services.categorisation import (
    CARD_PAYMENT_CATEGORY,
    INVESTMENTS_CATEGORY,
    SALARY_CATEGORY,
)
from app.services.periods import period_bounds

View = Literal["all", "uncategorised", "card", "investments", "income", "added"]
VIEWS: tuple[View, ...] = ("all", "uncategorised", "card", "investments", "income", "added")
SPENDING_TYPES = ("EXPENSE", "FEE", "REFUND")


def _system_category(name: str) -> ColumnElement[bool]:
    wanted = select(Category.id).where(Category.user_id.is_(None), Category.name == name)
    return Transaction.category_id.in_(wanted)


def on_card(user_id: uuid.UUID) -> ColumnElement[bool]:
    cards = select(FinancialAccount.id).where(
        FinancialAccount.user_id == user_id, FinancialAccount.account_type == "CREDIT_CARD"
    )
    return Transaction.account_id.in_(cards)


def invested() -> ColumnElement[bool]:
    return and_(Transaction.transaction_type == "TRANSFER", _system_category(INVESTMENTS_CATEGORY))


def card_bill_from_bank(user_id: uuid.UUID) -> ColumnElement[bool]:
    return and_(
        Transaction.direction == "DEBIT",
        Transaction.transaction_type == "TRANSFER",
        _system_category(CARD_PAYMENT_CATEGORY),
        ~on_card(user_id),
    )


def in_view(user_id: uuid.UUID, view: View) -> ColumnElement[bool]:
    if view == "uncategorised":
        return Transaction.category_id.is_(None)
    if view == "card":
        return or_(on_card(user_id), card_bill_from_bank(user_id))
    if view == "investments":
        return invested()
    if view == "income":
        return Transaction.transaction_type == "INCOME"
    if view == "added":
        return Transaction.import_id.is_(None)
    return true()


def salary() -> ColumnElement[bool]:
    return and_(Transaction.transaction_type == "INCOME", _system_category(SALARY_CATEGORY))


def owned_in_period(
    user_id: uuid.UUID, month: str | None, financial_year: int | None
) -> list[ColumnElement[bool]]:
    conditions = [Transaction.user_id == user_id]
    if bounds := period_bounds(month, financial_year):
        conditions += [
            Transaction.transaction_date >= bounds[0],
            Transaction.transaction_date < bounds[1],
        ]
    return conditions
