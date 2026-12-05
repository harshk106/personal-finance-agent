"""Who a transaction was with, and the category the user chose for them."""

import re
import uuid

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models import Category, PayeeRule
from app.services import audit
from app.services.errors import NotFound

_UPI_ID = re.compile(r"[a-z0-9._]{2,}@[a-z][a-z0-9]+")
# Words that describe how money moved, not who it moved to.
_NOISE = frozenset(
    "upi imps neft rtgs ach nach ecs pos atm dr cr p2a p2m p2p to from by for the of via "
    "payment payments paid pay transfer trf txn transaction ref no chq cheque clg mandate "
    "debit credit bank hdfc hdfcbank icici sbi sbin axis axisbank utib kotak yesb yes "
    "mob mobile inb net online".split()
)


def payee_key(description: str) -> str | None:
    """A stable name for the other party, or None when the text does not identify one.

    The UPI ID when there is one. Otherwise the words left after dropping payment jargon and
    anything with digits (reference numbers, dates). Matching is exact, to avoid merging
    different people.
    """
    text = description.lower()
    if found := _UPI_ID.search(text):
        return found.group()
    words = [
        word
        for word in re.split(r"[^a-z0-9]+", text)
        if len(word) > 1 and word not in _NOISE and not any(c.isdigit() for c in word)
    ]
    key = " ".join(words)
    return key if len(key) >= 4 else None


def chosen(db: Session, user_id: uuid.UUID) -> dict[tuple[str, str], Category]:
    """Remembered categories, by (payee key, direction)."""
    rows = db.execute(
        select(PayeeRule.payee_key, PayeeRule.direction, Category)
        .join(Category, Category.id == PayeeRule.category_id)
        .where(PayeeRule.user_id == user_id)
    )
    return {(key, direction): category for key, direction, category in rows}


def remember(
    db: Session, user_id: uuid.UUID, key: str, direction: str, category_id: uuid.UUID
) -> None:
    statement = insert(PayeeRule).values(
        user_id=user_id, payee_key=key, direction=direction, category_id=category_id
    )
    db.execute(
        statement.on_conflict_do_update(
            index_elements=["user_id", "payee_key", "direction"],
            set_={"category_id": category_id},
        )
    )


def forget_key(db: Session, user_id: uuid.UUID, key: str, direction: str) -> None:
    db.execute(
        delete(PayeeRule).where(
            PayeeRule.user_id == user_id,
            PayeeRule.payee_key == key,
            PayeeRule.direction == direction,
        )
    )


def list_rules(db: Session, user_id: uuid.UUID) -> list[dict]:
    rows = db.execute(
        select(PayeeRule.id, PayeeRule.payee_key, PayeeRule.direction, Category.name)
        .join(Category, Category.id == PayeeRule.category_id)
        .where(PayeeRule.user_id == user_id)
        .order_by(PayeeRule.payee_key)
    )
    return [
        {"id": key, "payee": payee, "direction": direction, "category_name": name}
        for key, payee, direction, name in rows
    ]


def forget(db: Session, user_id: uuid.UUID, rule_id: uuid.UUID) -> None:
    """Stop applying a remembered category. Existing transactions keep theirs."""
    owned = select(PayeeRule).where(PayeeRule.id == rule_id, PayeeRule.user_id == user_id)
    rule = db.scalar(owned)
    if rule is None:
        raise NotFound("Remembered payee not found")
    db.delete(rule)
    audit.record(db, user_id, "payee.forget", "payee_rule", rule_id)
    db.commit()
