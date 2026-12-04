import uuid
from typing import Any

from sqlalchemy import CheckConstraint, Index, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.mixins import CreatedAtMixin, OwnedMixin, UuidPrimaryKeyMixin


class AuditEvent(UuidPrimaryKeyMixin, OwnedMixin, CreatedAtMixin, Base):
    """Append-only: the application role may insert and read, never update or delete."""

    __tablename__ = "audit_events"
    __table_args__ = (
        CheckConstraint("actor IN ('USER', 'SYSTEM', 'ADMIN', 'AGENT')", name="actor"),
        Index(None, "user_id", "created_at"),
    )

    actor: Mapped[str] = mapped_column(Text)
    action: Mapped[str] = mapped_column(Text)
    entity_type: Mapped[str | None] = mapped_column(Text)
    entity_id: Mapped[uuid.UUID | None]
    # `metadata` is reserved by SQLAlchemy, so the attribute has a different name.
    event_metadata: Mapped[dict[str, Any] | None] = mapped_column("metadata", JSONB)
