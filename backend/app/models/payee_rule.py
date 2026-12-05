import uuid

from sqlalchemy import CheckConstraint, ForeignKey, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.mixins import OwnedMixin, TimestampMixin, UuidPrimaryKeyMixin


class PayeeRule(UuidPrimaryKeyMixin, OwnedMixin, TimestampMixin, Base):
    """The category a user chose for a payee, applied to later transactions with it."""

    __tablename__ = "payee_rules"
    __table_args__ = (
        UniqueConstraint("user_id", "payee_key", "direction"),
        CheckConstraint("direction IN ('CREDIT', 'DEBIT')", name="direction"),
    )

    payee_key: Mapped[str] = mapped_column(Text)
    direction: Mapped[str] = mapped_column(Text)
    category_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("categories.id", ondelete="CASCADE"))
