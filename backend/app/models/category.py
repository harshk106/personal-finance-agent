import uuid

from sqlalchemy import CheckConstraint, ForeignKey, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.mixins import TimestampMixin, UuidPrimaryKeyMixin


class Category(UuidPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "categories"
    __table_args__ = (
        # NULLS NOT DISTINCT: system categories (user_id NULL) must also have unique names.
        UniqueConstraint("user_id", "name", postgresql_nulls_not_distinct=True),
        CheckConstraint("category_type IN ('EXPENSE', 'INCOME', 'TRANSFER')", name="category_type"),
    )

    # NULL means a system default category, visible to every user.
    user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(Text)
    category_type: Mapped[str] = mapped_column(Text)
    parent_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("categories.id", ondelete="SET NULL")
    )
