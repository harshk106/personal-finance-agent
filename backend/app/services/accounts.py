import uuid
from typing import Literal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import FinancialAccount
from app.services import audit
from app.services.errors import NotFound


def list_accounts(db: Session, user_id: uuid.UUID) -> list[FinancialAccount]:
    query = select(FinancialAccount).where(FinancialAccount.user_id == user_id)
    return list(db.scalars(query.order_by(FinancialAccount.created_at)))


def get_account(db: Session, user_id: uuid.UUID, account_id: uuid.UUID) -> FinancialAccount:
    account = db.scalar(
        select(FinancialAccount).where(
            FinancialAccount.id == account_id, FinancialAccount.user_id == user_id
        )
    )
    if account is None:
        raise NotFound("Account not found")
    return account


Source = Literal["BANK", "CREDIT_CARD"]
_SOURCES: dict[Source, tuple[tuple[str, ...], str]] = {
    "BANK": (("SAVINGS", "CURRENT"), "Bank account"),
    "CREDIT_CARD": (("CREDIT_CARD",), "Credit card"),
}


def default_account(db: Session, user_id: uuid.UUID, source: Source) -> FinancialAccount:
    """The account uploads of this kind go to, created on first use. The caller commits."""
    # Held until commit, so two first uploads cannot each create an account.
    db.execute(select(func.pg_advisory_xact_lock(func.hashtext(str(user_id)))))
    types, name = _SOURCES[source]
    existing = db.scalar(
        select(FinancialAccount)
        .where(FinancialAccount.user_id == user_id, FinancialAccount.account_type.in_(types))
        .order_by(FinancialAccount.created_at, FinancialAccount.id)
        .limit(1)
    )
    if existing:
        return existing
    account = FinancialAccount(user_id=user_id, account_name=name, account_type=types[0])
    db.add(account)
    db.flush()
    audit.record(db, user_id, "account.create", "financial_account", account.id)
    return account


def create_account(
    db: Session,
    user_id: uuid.UUID,
    account_name: str,
    account_type: str,
    institution_name: str | None,
    last4: str | None,
) -> FinancialAccount:
    account = FinancialAccount(
        user_id=user_id,
        account_name=account_name,
        account_type=account_type,
        institution_name=institution_name,
        account_number_last4=last4,
    )
    db.add(account)
    db.flush()
    audit.record(db, user_id, "account.create", "financial_account", account.id)
    db.commit()
    db.refresh(account)
    return account
