import secrets

from fastapi import APIRouter, HTTPException, Request, Response, status

from app.api.dependencies import SESSION_COOKIE, CurrentUser, DbSession
from app.core.config import get_settings
from app.core.rate_limit import FailureLimiter
from app.core.security import create_token
from app.models import User
from app.schemas.auth import LoginRequest, RegisterRequest, UserResponse
from app.services import auth

router = APIRouter(prefix="/auth", tags=["auth"])

login_limiter = FailureLimiter(max_failures=5, window_seconds=15 * 60)
invite_limiter = FailureLimiter(max_failures=5, window_seconds=15 * 60)


def _check_invite(body: RegisterRequest, request: Request) -> None:
    settings = get_settings()
    expected = settings.invite_code
    if expected is None:
        if settings.is_local:
            return
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Sign-up is closed.")
    key = request.client.host if request.client else "-"
    if not invite_limiter.try_acquire(key):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many attempts. Try later.")
    given = body.invite_code.get_secret_value() if body.invite_code else ""
    if not secrets.compare_digest(given.encode(), expected.get_secret_value().encode()):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "That invite code is not valid.")
    invite_limiter.reset(key)


def _set_session_cookie(response: Response, signed_in: auth.SignedIn) -> None:
    settings = get_settings()
    response.set_cookie(
        SESSION_COOKIE,
        create_token(signed_in.user.id, signed_in.session.id, signed_in.session.expires_at),
        max_age=settings.session_hours * 3600,
        httponly=True,
        secure=not settings.is_local,
        samesite="lax",
        path="/",
    )


# Plain `def` routes: password hashing and database calls block, so they run in the thread pool.
@router.post("/register", status_code=status.HTTP_201_CREATED, response_model=UserResponse)
def register(body: RegisterRequest, request: Request, response: Response, db: DbSession) -> User:
    _check_invite(body, request)
    try:
        signed_in = auth.register(db, body.email, body.password.get_secret_value(), body.full_name)
    except auth.EmailAlreadyRegistered:
        raise HTTPException(status.HTTP_409_CONFLICT, "Email is already registered") from None
    _set_session_cookie(response, signed_in)
    return signed_in.user


@router.post("/login", response_model=UserResponse)
def log_in(body: LoginRequest, request: Request, response: Response, db: DbSession) -> User:
    key = f"{request.client.host if request.client else '-'}|{body.email}"
    if not login_limiter.try_acquire(key):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many attempts. Try later.")
    try:
        signed_in = auth.log_in(db, body.email, body.password.get_secret_value())
    except auth.InvalidCredentials:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Wrong email or password") from None
    login_limiter.reset(key)
    _set_session_cookie(response, signed_in)
    return signed_in.user


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def log_out(response: Response, signed_in: CurrentUser, db: DbSession) -> None:
    auth.log_out(db, signed_in)
    response.delete_cookie(SESSION_COOKIE, path="/")


@router.get("/me", response_model=UserResponse)
def me(signed_in: CurrentUser) -> User:
    return signed_in.user
