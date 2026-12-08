"""The stored conversation between a user and the assistant."""

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.models import ChatMessage
from app.services import audit

# How much of the conversation the model sees: plain text of recent turns only.
HISTORY_MESSAGES = 12
SHOWN_MESSAGES = 100


def list_messages(db: Session, user_id: uuid.UUID) -> list[ChatMessage]:
    recent = (
        select(ChatMessage)
        .where(ChatMessage.user_id == user_id)
        .order_by(ChatMessage.seq.desc())
        .limit(SHOWN_MESSAGES)
    )
    return list(reversed(db.scalars(recent).all()))


def history_for_model(db: Session, user_id: uuid.UUID) -> list[dict[str, str]]:
    messages = list_messages(db, user_id)[-HISTORY_MESSAGES:]
    while messages and messages[0].role != "user":
        messages.pop(0)
    return [{"role": m.role, "content": m.content} for m in messages]


def questions_in_last_hour(db: Session, user_id: uuid.UUID) -> int:
    since = datetime.now(UTC) - timedelta(hours=1)
    return db.scalar(
        select(func.count())
        .select_from(ChatMessage)
        .where(
            ChatMessage.user_id == user_id,
            ChatMessage.role == "user",
            ChatMessage.created_at >= since,
        )
    )


def save_exchange(
    db: Session,
    user_id: uuid.UUID,
    question: str,
    answer: str,
    sources: list[dict[str, Any]],
    unverified: list[str],
) -> list[ChatMessage]:
    asked = ChatMessage(user_id=user_id, role="user", content=question)
    replied = ChatMessage(
        user_id=user_id,
        role="assistant",
        content=answer,
        sources=sources,
        unverified=unverified,
    )
    db.add_all([asked, replied])
    db.flush()
    audit.record(db, user_id, "chat.ask", "chat_message", replied.id, {"tool_calls": len(sources)})
    db.commit()
    return [asked, replied]


def clear(db: Session, user_id: uuid.UUID) -> None:
    db.execute(delete(ChatMessage).where(ChatMessage.user_id == user_id))
    audit.record(db, user_id, "chat.clear")
    db.commit()
