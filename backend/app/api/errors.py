"""Application-wide error responses."""

import logging

from fastapi import Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import OperationalError

from app.ingestion.parser import StatementError
from app.services.errors import Conflict, Invalid, NotFound

logger = logging.getLogger(__name__)


async def validation_error_handler(request: Request, error: RequestValidationError) -> JSONResponse:
    """Say what was wrong without repeating the input, which can hold passwords."""
    details = [{key: item[key] for key in ("type", "loc", "msg")} for item in error.errors()]
    # `loc` can include client-supplied keys, so make sure it can be encoded.
    for detail in details:
        detail["loc"] = [
            part.encode("utf-8", "replace").decode() if isinstance(part, str) else part
            for part in detail["loc"]
        ]
    return JSONResponse({"detail": details}, status_code=status.HTTP_422_UNPROCESSABLE_CONTENT)


async def database_unavailable_handler(request: Request, error: OperationalError) -> JSONResponse:
    # Log the error type only: driver messages can include connection details.
    logger.error("Database unavailable: %s", type(error.orig).__name__)
    return JSONResponse(
        {"detail": "Service temporarily unavailable"},
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
    )


_SERVICE_STATUS = {
    NotFound: status.HTTP_404_NOT_FOUND,
    Conflict: status.HTTP_409_CONFLICT,
    Invalid: status.HTTP_422_UNPROCESSABLE_CONTENT,
    StatementError: status.HTTP_422_UNPROCESSABLE_CONTENT,
}


async def service_error_handler(request: Request, error: Exception) -> JSONResponse:
    """These messages are written for users and contain no statement data."""
    return JSONResponse({"detail": str(error)}, status_code=_SERVICE_STATUS[type(error)])
