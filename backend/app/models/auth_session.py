from datetime import datetime

from sqlalchemy import DateTime, Index
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.mixins import CreatedAtMixin, OwnedMixin, UuidPrimaryKeyMixin


class AuthSession(UuidPrimaryKeyMixin, OwnedMixin, CreatedAtMixin, Base):
    """One signed-in browser. Deleting the row signs it out, even if its token has not expired."""

    __tablename__ = "auth_sessions"
    __table_args__ = (Index(None, "user_id"),)

    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
