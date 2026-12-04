"""Database engine, per-request sessions and the Row-Level Security user context."""

import uuid
from collections.abc import Iterator
from functools import lru_cache

from sqlalchemy import Connection, Engine, create_engine, event, text
from sqlalchemy.orm import Session, SessionTransaction, sessionmaker

from app.core.config import get_settings

_USER_KEY = "current_user_id"
_SET_USER = text("SELECT set_config('app.current_user_id', :user_id, true)")


@lru_cache
def get_engine() -> Engine:
    """Create the engine on first use. No connection is opened until a query runs."""
    return create_engine(
        get_settings().database_url,
        pool_pre_ping=True,
        # Keeps emails, hashes and statement contents out of error messages and logs.
        hide_parameters=True,
        connect_args={"connect_timeout": 5},
    )


@lru_cache
def get_session_factory() -> sessionmaker[Session]:
    return sessionmaker(bind=get_engine(), expire_on_commit=False)


def get_db() -> Iterator[Session]:
    """FastAPI dependency: one session per request, closed afterwards."""
    with get_session_factory()() as session:
        yield session


def set_current_user(session: Session, user_id: uuid.UUID) -> None:
    """Scope the session to one user. Until this is called, user data is invisible."""
    session.info[_USER_KEY] = str(user_id)
    if session.in_transaction():
        session.execute(_SET_USER, {"user_id": str(user_id)})


@event.listens_for(Session, "after_begin")
def _apply_current_user(
    session: Session, transaction: SessionTransaction, connection: Connection
) -> None:
    # The setting is transaction-local, so it cannot leak through the connection pool.
    # That also means every new transaction has to set it again.
    if user_id := session.info.get(_USER_KEY):
        connection.execute(_SET_USER, {"user_id": user_id})
