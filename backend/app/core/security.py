"""Password hashing and signed session tokens."""

import uuid
from datetime import UTC, datetime

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from app.core.config import get_settings

_ALGORITHM = "HS256"
_hasher = PasswordHasher()
# Verified when no account matches, so response time does not reveal whether an email exists.
_DUMMY_HASH = _hasher.hash("no-account-has-this-password")


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str | None) -> bool:
    try:
        _hasher.verify(password_hash or _DUMMY_HASH, password)
    except (VerificationError, InvalidHashError):
        return False
    return password_hash is not None


def needs_rehash(password_hash: str) -> bool:
    return _hasher.check_needs_rehash(password_hash)


def create_token(user_id: uuid.UUID, session_id: uuid.UUID, expires_at: datetime) -> str:
    claims = {
        "sub": str(user_id),
        "sid": str(session_id),
        "iat": datetime.now(UTC),
        "exp": expires_at,
    }
    secret = get_settings().token_secret.get_secret_value()
    return jwt.encode(claims, secret, algorithm=_ALGORITHM)


def read_token(token: str) -> tuple[uuid.UUID, uuid.UUID] | None:
    """Return (user_id, session_id), or None if the token is invalid or expired."""
    secret = get_settings().token_secret.get_secret_value()
    try:
        claims = jwt.decode(
            token, secret, algorithms=[_ALGORITHM], options={"require": ["exp", "sub", "sid"]}
        )
        return uuid.UUID(claims["sub"]), uuid.UUID(claims["sid"])
    except (jwt.InvalidTokenError, ValueError):
        return None
