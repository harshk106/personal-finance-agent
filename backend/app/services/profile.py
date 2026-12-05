"""The figures a user enters about themselves: salary and money in the bank."""

import uuid
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Literal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import ImportJob, User
from app.services import audit
from app.services.periods import month_bounds


@dataclass(frozen=True)
class Profile:
    monthly_salary: Decimal | None
    bank_balance: Decimal | None
    bank_balance_on: date | None
    bank_balance_from: Literal["you", "statement"] | None
    salary_next_month: bool
    # `YYYY-MM`
    salary_until: str | None


def _paise(amount: Decimal | None) -> Decimal | None:
    return None if amount is None else amount.quantize(Decimal("0.01"))


def get_profile(db: Session, user_id: uuid.UUID) -> Profile:
    """The balance is whichever is more recent: the one entered or the latest statement's."""
    user = db.get_one(User, user_id)
    latest = db.execute(
        select(ImportJob.closing_balance, ImportJob.closing_balance_on)
        .where(ImportJob.user_id == user_id, ImportJob.closing_balance.is_not(None))
        .order_by(ImportJob.closing_balance_on.desc(), ImportJob.created_at.desc())
        .limit(1)
    ).one_or_none()
    balance = (None, None, None)
    entered = user.bank_balance is not None
    if entered and (latest is None or user.bank_balance_on >= latest[1]):
        balance = (user.bank_balance, user.bank_balance_on, "you")
    elif latest:
        balance = (latest[0], latest[1], "statement")
    until = user.salary_until
    return Profile(
        user.monthly_salary,
        *balance,
        salary_next_month=user.salary_next_month,
        salary_until=None if until is None else f"{until:%Y-%m}",
    )


def set_salary(db: Session, user_id: uuid.UUID, changes: dict) -> Profile:
    """`changes` holds only what the request named, so the rest is left as it was."""
    user = db.get_one(User, user_id)
    if "monthly_salary" in changes:
        user.monthly_salary = _paise(changes["monthly_salary"])
    if "same_until" in changes:
        month = changes["same_until"]
        user.salary_until = None if month is None else month_bounds(month)[0]
    if changes.get("pays_next_month") is not None:
        user.salary_next_month = changes["pays_next_month"]
    audit.record(db, user_id, "profile.salary", "user", user_id)
    db.commit()
    return get_profile(db, user_id)


def set_balance(db: Session, user_id: uuid.UUID, amount: Decimal | None) -> Profile:
    user = db.get_one(User, user_id)
    user.bank_balance = _paise(amount)
    user.bank_balance_on = None if amount is None else date.today()
    audit.record(db, user_id, "profile.balance", "user", user_id)
    db.commit()
    return get_profile(db, user_id)
