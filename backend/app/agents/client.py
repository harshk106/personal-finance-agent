"""The Anthropic client, created per request so a key added later is picked up."""

import anthropic
from fastapi import HTTPException, status

from app.core.config import get_settings

SETUP_HELP = (
    "The assistant is not set up yet. Run `ant auth login`, or put ANTHROPIC_API_KEY in "
    "backend/.env, then restart the backend."
)


def is_missing_credentials(error: Exception) -> bool:
    """Whether a failure means there is no usable key, rather than a problem with a request."""
    if isinstance(error, anthropic.AuthenticationError):
        return True
    return isinstance(error, (TypeError, anthropic.AnthropicError)) and any(
        word in str(error).lower() for word in ("api_key", "authentication method", "auth_token")
    )


def get_client() -> anthropic.Anthropic:
    key = get_settings().anthropic_api_key
    try:
        return anthropic.Anthropic(api_key=key.get_secret_value()) if key else anthropic.Anthropic()
    except Exception as error:  # noqa: BLE001 - any failure here means no usable credentials
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, SETUP_HELP) from error
