import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.models import AuditEvent


def record(
    db: Session,
    user_id: uuid.UUID,
    action: str,
    entity_type: str | None = None,
    entity_id: uuid.UUID | None = None,
    details: dict[str, Any] | None = None,
) -> None:
    """Add an audit event to the current transaction. Never pass statement contents."""
    db.add(
        AuditEvent(
            user_id=user_id,
            actor="USER",
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            event_metadata=details,
        )
    )
