"""Shared FastAPI dependencies."""

from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.core.security import read_token
from app.db.session import get_db
from app.services.auth import SignedIn, find_signed_in

SESSION_COOKIE = "finance_session"

DbSession = Annotated[Session, Depends(get_db)]


def require_user(request: Request, db: DbSession) -> SignedIn:
    """Authenticate the request and scope its database session to that user.

    Every route that touches user data must depend on this.
    """
    claims = read_token(request.cookies.get(SESSION_COOKIE, ""))
    signed_in = find_signed_in(db, *claims) if claims else None
    if signed_in is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Not signed in")
    return signed_in


CurrentUser = Annotated[SignedIn, Depends(require_user)]
