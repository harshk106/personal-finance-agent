"""Registration, login and session lifecycle."""

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import hash_password, needs_rehash, verify_password
from app.db.session import set_current_user
from app.models import AuditEvent, AuthSession, User


class EmailAlreadyRegistered(Exception):
    pass


class InvalidCredentials(Exception):
    pass


@dataclass(frozen=True)
class SignedIn:
    user: User
    session: AuthSession


def register(db: Session, email: str, password: str, full_name: str | None) -> SignedIn:
    user = User(
        id=uuid.uuid4(), email=email, password_hash=hash_password(password), full_name=full_name
    )
    set_current_user(db, user.id)
    db.add(user)
    try:
        db.flush()
    except IntegrityError as error:
        db.rollback()
        if error.orig.diag.constraint_name == "uq_users_email":
            raise EmailAlreadyRegistered from None
        raise
    return _start_session(db, user, "auth.register")


def log_in(db: Session, email: str, password: str) -> SignedIn:
    # No user is set yet, so RLS hides every row. `find_login` is the one narrow way around that.
    found = db.execute(
        text("SELECT user_id, password_hash FROM find_login(:email)"), {"email": email}
    ).one_or_none()
    password_hash = found.password_hash if found else None
    if not verify_password(password, password_hash):
        raise InvalidCredentials

    set_current_user(db, found.user_id)
    user = db.get_one(User, found.user_id)
    if needs_rehash(password_hash):
        user.password_hash = hash_password(password)
    return _start_session(db, user, "auth.login")


def find_signed_in(db: Session, user_id: uuid.UUID, session_id: uuid.UUID) -> SignedIn | None:
    """Load a session named by a verified token. None if it was ended or has expired."""
    set_current_user(db, user_id)
    row = db.execute(
        select(User, AuthSession)
        .join(AuthSession, AuthSession.user_id == User.id)
        .where(
            User.id == user_id,
            AuthSession.id == session_id,
            AuthSession.expires_at > datetime.now(UTC),
        )
    ).one_or_none()
    return SignedIn(*row) if row else None


def log_out(db: Session, signed_in: SignedIn) -> None:
    db.execute(delete(AuthSession).where(AuthSession.id == signed_in.session.id))
    _audit(db, signed_in.user.id, "auth.logout")
    db.commit()


def _start_session(db: Session, user: User, action: str) -> SignedIn:
    now = datetime.now(UTC)
    db.execute(delete(AuthSession).where(AuthSession.expires_at <= now))
    session = AuthSession(
        user_id=user.id, expires_at=now + timedelta(hours=get_settings().session_hours)
    )
    db.add(session)
    _audit(db, user.id, action)
    db.commit()
    db.refresh(user)
    return SignedIn(user, session)


def _audit(db: Session, user_id: uuid.UUID, action: str) -> None:
    db.add(AuditEvent(user_id=user_id, actor="USER", action=action))
