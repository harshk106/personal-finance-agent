import uuid
from datetime import date
from decimal import Decimal

from sqlalchemy import (
    CHAR,
    CheckConstraint,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Numeric,
    Text,
    UniqueConstraint,
    false,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.mixins import OwnedMixin, TimestampMixin, UuidPrimaryKeyMixin


class Transaction(UuidPrimaryKeyMixin, OwnedMixin, TimestampMixin, Base):
    __tablename__ = "transactions"
    __table_args__ = (
        ForeignKeyConstraint(
            ["account_id", "user_id"],
            ["financial_accounts.id", "financial_accounts.user_id"],
            ondelete="CASCADE",
        ),
        # An imported row must match its import job's user and account. Skipped when import_id
        # is NULL (manual entry).
        ForeignKeyConstraint(
            ["import_id", "user_id", "account_id"],
            ["import_jobs.id", "import_jobs.user_id", "import_jobs.account_id"],
        ),
        UniqueConstraint("user_id", "account_id", "fingerprint"),
        CheckConstraint("amount > 0", name="amount_positive"),
        CheckConstraint("currency ~ '^[A-Z]{3}$'", name="currency_code"),
        CheckConstraint("direction IN ('CREDIT', 'DEBIT')", name="direction"),
        CheckConstraint(
            "transaction_type IN ('INCOME', 'EXPENSE', 'TRANSFER', 'REFUND', 'FEE')",
            name="transaction_type",
        ),
        CheckConstraint(
            "categorisation_source IN ('RULE', 'MODEL', 'USER')", name="categorisation_source"
        ),
        Index(None, "user_id", "transaction_date"),
        Index(None, "user_id", "category_id", "transaction_date"),
    )

    account_id: Mapped[uuid.UUID]
    import_id: Mapped[uuid.UUID | None]
    category_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("categories.id", ondelete="SET NULL")
    )
    transaction_date: Mapped[date]
    amount: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    currency: Mapped[str] = mapped_column(CHAR(3))
    direction: Mapped[str] = mapped_column(Text)
    transaction_type: Mapped[str] = mapped_column(Text)
    raw_description: Mapped[str] = mapped_column(Text)
    description: Mapped[str | None] = mapped_column(Text)
    merchant: Mapped[str | None] = mapped_column(Text)
    source_reference: Mapped[str | None] = mapped_column(Text)
    fingerprint: Mapped[str] = mapped_column(CHAR(64))
    categorisation_source: Mapped[str | None] = mapped_column(Text)
    # Cash spending that came out of an ATM withdrawal, which already counted as spending.
    paid_from_cash: Mapped[bool] = mapped_column(server_default=false())
    # A hand-added expense the user said is not in the statement.
    match_dismissed: Mapped[bool] = mapped_column(server_default=false())
    # A statement row that took over a hand-added expense's category.
    merged_with_entry: Mapped[bool] = mapped_column(server_default=false())

    @property
    def manual(self) -> bool:
        """Added by hand rather than imported from a statement."""
        return self.import_id is None
