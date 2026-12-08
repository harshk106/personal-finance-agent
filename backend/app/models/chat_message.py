from typing import Any

from sqlalchemy import BigInteger, CheckConstraint, Identity, Index, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.mixins import CreatedAtMixin, OwnedMixin, UuidPrimaryKeyMixin


class ChatMessage(UuidPrimaryKeyMixin, OwnedMixin, CreatedAtMixin, Base):
    """One turn of the user's conversation with the assistant."""

    __tablename__ = "chat_messages"
    __table_args__ = (
        CheckConstraint("role IN ('user', 'assistant')", name="role"),
        Index(None, "user_id", "seq"),
    )

    # Orders messages saved in one database transaction, which share a timestamp.
    seq: Mapped[int] = mapped_column(BigInteger, Identity(), unique=True)
    role: Mapped[str] = mapped_column(Text)
    content: Mapped[str] = mapped_column(Text)
    # What an answer was based on: tool names and their inputs, never statement contents.
    sources: Mapped[list[dict[str, Any]] | None] = mapped_column(JSONB)
    # Rupee amounts in an answer that no tool result contained.
    unverified: Mapped[list[str] | None] = mapped_column(JSONB)
