"""Validation shared by request schemas."""


def ensure_storable(value: str) -> str:
    """Refuse text that JSON allows but UTF-8 or PostgreSQL cannot hold."""
    if any(char == "\x00" or "\ud800" <= char <= "\udfff" for char in value):
        raise ValueError("contains characters that are not allowed")
    return value
