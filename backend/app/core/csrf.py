"""Reject state-changing browser requests that come from an unknown origin.

Authentication uses a cookie, and SameSite=Lax still lets other ports on the same host send it.
"""

from fastapi import Request, Response, status
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint

from app.core.config import get_settings

_SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


class OriginCheckMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        origin = request.headers.get("origin")
        if request.method not in _SAFE_METHODS and origin:
            own_origin = f"{request.url.scheme}://{request.url.netloc}"
            if origin != own_origin and origin not in get_settings().cors_origins:
                return JSONResponse(
                    {"detail": "Origin not allowed"}, status_code=status.HTTP_403_FORBIDDEN
                )
        return await call_next(request)
