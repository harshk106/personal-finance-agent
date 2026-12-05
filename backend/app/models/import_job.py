import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    CHAR,
    CheckConstraint,
    DateTime,
    ForeignKeyConstraint,
    Index,
    Numeric,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.mixins import CreatedAtMixin, OwnedMixin, UuidPrimaryKeyMixin


class ImportJob(UuidPrimaryKeyMixin, OwnedMixin, CreatedAtMixin, Base):
    __tablename__ = "import_jobs"
    __table_args__ = (
        ForeignKeyConstraint(
            ["account_id", "user_id"],
            ["financial_accounts.id", "financial_accounts.user_id"],
            ondelete="CASCADE",
        ),
        UniqueConstraint("id", "user_id", "account_id"),
        CheckConstraint("file_type IN ('CSV', 'XLSX', 'XLS', 'PDF')", name="file_type"),
        CheckConstraint(
            "status IN ('PENDING', 'PROCESSING', 'COMPLETED', 'FAILED')", name="status"
        ),
        CheckConstraint(
            "total_rows >= 0 AND successful_rows >= 0 AND failed_rows >= 0 AND duplicate_rows >= 0",
            name="row_counts",
        ),
        Index(None, "user_id", "file_sha256"),
    )

    account_id: Mapped[uuid.UUID]
    file_name: Mapped[str] = mapped_column(Text)
    file_type: Mapped[str] = mapped_column(Text)
    file_sha256: Mapped[str] = mapped_column(CHAR(64))
    storage_key: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text, server_default=text("'PENDING'"))
    total_rows: Mapped[int] = mapped_column(server_default=text("0"))
    successful_rows: Mapped[int] = mapped_column(server_default=text("0"))
    failed_rows: Mapped[int] = mapped_column(server_default=text("0"))
    duplicate_rows: Mapped[int] = mapped_column(server_default=text("0"))
    error_report: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # The bank's own balance after the latest row, when the statement shows one.
    closing_balance: Mapped[Decimal | None] = mapped_column(Numeric(18, 2))
    closing_balance_on: Mapped[date | None]
