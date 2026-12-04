from sqlalchemy import CHAR, CheckConstraint, Index, Text, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.mixins import OwnedMixin, TimestampMixin, UuidPrimaryKeyMixin


class FinancialAccount(UuidPrimaryKeyMixin, OwnedMixin, TimestampMixin, Base):
    __tablename__ = "financial_accounts"
    __table_args__ = (
        # Target for composite foreign keys, so child rows cannot point at another user's account.
        UniqueConstraint("id", "user_id"),
        CheckConstraint(
            "account_type IN ('SAVINGS', 'CURRENT', 'CREDIT_CARD', 'WALLET', 'CASH')",
            name="account_type",
        ),
        CheckConstraint("account_number_last4 ~ '^[0-9]{4}$'", name="last4_digits"),
        CheckConstraint("currency ~ '^[A-Z]{3}$'", name="currency_code"),
        Index(None, "user_id"),
    )

    account_name: Mapped[str] = mapped_column(Text)
    account_type: Mapped[str] = mapped_column(Text)
    institution_name: Mapped[str | None] = mapped_column(Text)
    account_number_last4: Mapped[str | None] = mapped_column(CHAR(4))
    currency: Mapped[str] = mapped_column(CHAR(3), server_default=text("'INR'"))
    is_active: Mapped[bool] = mapped_column(server_default=text("true"))
