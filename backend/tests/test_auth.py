import json
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta

import jwt
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import Engine, select, text
from sqlalchemy.orm import Session

from app.api.dependencies import SESSION_COOKIE
from app.core.config import Settings
from app.core.security import create_token
from app.db.session import get_engine
from app.main import app
from app.models import AuditEvent, AuthSession, User

EMAIL = "asha@example.com"
PASSWORD = "correct-horse-battery"


def _register(client: TestClient, email: str = EMAIL, password: str = PASSWORD):
    return client.post("/auth/register", json={"email": email, "password": password})


def _log_in(client: TestClient, email: str = EMAIL, password: str = PASSWORD):
    return client.post("/auth/login", json={"email": email, "password": password})


def test_register_signs_the_user_in(client: TestClient) -> None:
    response = _register(client, email="Asha@Example.com")

    assert response.status_code == 201
    assert response.json()["email"] == EMAIL
    assert set(response.json()) == {"id", "email", "full_name", "role"}
    cookie = response.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=lax" in cookie
    assert client.get("/auth/me").json()["email"] == EMAIL


def test_password_is_stored_only_as_a_hash(client: TestClient, owner_engine: Engine) -> None:
    _register(client)
    with Session(owner_engine) as session:
        stored = session.scalar(select(User.password_hash))
    assert stored.startswith("$argon2id$") and PASSWORD not in stored


def test_email_can_be_registered_once(client: TestClient) -> None:
    _register(client)
    assert _register(client, email=EMAIL.upper()).status_code == 409


@pytest.mark.parametrize(
    "body",
    [
        {"email": "not-an-email", "password": PASSWORD},
        {"email": EMAIL, "password": "short"},
        {"email": EMAIL, "password": "x" * 129},
    ],
)
def test_invalid_registration_is_rejected(client: TestClient, body: dict[str, str]) -> None:
    assert client.post("/auth/register", json=body).status_code == 422


def test_login_and_logout(client: TestClient, owner_engine: Engine) -> None:
    _register(client)
    client.cookies.clear()
    assert client.get("/auth/me").status_code == 401

    assert _log_in(client).status_code == 200
    stolen = client.cookies[SESSION_COOKIE]
    assert client.post("/auth/logout").status_code == 204
    assert client.get("/auth/me").status_code == 401

    # A copy of the token is useless once the session has ended.
    client.cookies.set(SESSION_COOKIE, stolen)
    assert client.get("/auth/me").status_code == 401

    with Session(owner_engine) as session:
        actions = set(session.scalars(select(AuditEvent.action)))
    assert actions == {"auth.register", "auth.login", "auth.logout"}


def test_wrong_password_and_unknown_email_look_the_same(client: TestClient) -> None:
    _register(client)
    wrong = _log_in(client, password="wrong-password")
    unknown = _log_in(client, email="nobody@example.com")

    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()


def test_repeated_failures_are_blocked(client: TestClient) -> None:
    _register(client)
    for _ in range(5):
        assert _log_in(client, password="wrong-password").status_code == 401

    assert _log_in(client).status_code == 429


def test_each_user_sees_their_own_profile(client: TestClient) -> None:
    other = TestClient(app)
    _register(client)
    _register(other, email="ravi@example.com")

    assert client.get("/auth/me").json()["email"] == EMAIL
    assert other.get("/auth/me").json()["email"] == "ravi@example.com"


def test_forged_and_expired_tokens_are_rejected(client: TestClient, owner_engine: Engine) -> None:
    user_id = uuid.UUID(_register(client).json()["id"])
    with Session(owner_engine) as session:
        session_id = session.scalar(select(AuthSession.id))
    later = datetime.now(UTC) + timedelta(hours=1)
    claims = {"sub": str(user_id), "sid": str(session_id), "exp": later}
    tokens = [
        "garbage",
        jwt.encode(claims, "an-attackers-secret-of-sufficient-length", algorithm="HS256"),
        create_token(user_id, session_id, datetime.now(UTC) - timedelta(seconds=1)),
        create_token(uuid.uuid4(), session_id, later),
    ]
    for token in tokens:
        client.cookies.clear()
        client.cookies.set(SESSION_COOKIE, token)
        assert client.get("/auth/me").status_code == 401


def test_expired_session_row_is_rejected(client: TestClient, owner_engine: Engine) -> None:
    _register(client)
    with owner_engine.begin() as connection:
        connection.execute(
            text("UPDATE auth_sessions SET expires_at = now() - interval '1 minute'")
        )
    assert client.get("/auth/me").status_code == 401


@pytest.mark.parametrize(
    ("origin", "expected"),
    [
        ("http://localhost:3000", 201),
        ("http://testserver", 201),
        ("http://localhost:4000", 403),
        ("https://evil.example", 403),
    ],
)
def test_state_changes_from_unknown_origins_are_refused(
    client: TestClient, origin: str, expected: int
) -> None:
    response = client.post(
        "/auth/register",
        json={"email": EMAIL, "password": PASSWORD},
        headers={"Origin": origin},
    )
    assert response.status_code == expected


def test_deployment_requires_a_private_token_secret() -> None:
    with pytest.raises(ValidationError, match="TOKEN_SECRET"):
        Settings(environment="production", _env_file=None)
    Settings(environment="production", token_secret="s" * 48, _env_file=None)


@pytest.mark.parametrize(
    ("path", "field"),
    [
        ("/auth/register", "full_name"),
        ("/auth/register", "password"),
        ("/auth/login", "password"),
        ("/auth/login", "email"),
    ],
)
@pytest.mark.parametrize("bad", ["\\u0000", "\\ud800"], ids=["nul", "surrogate"])
def test_unstorable_text_is_rejected_cleanly(
    client: TestClient, path: str, field: str, bad: str
) -> None:
    body = {"email": EMAIL, "password": PASSWORD, "full_name": "Asha"}
    body[field] = "MARK" + body[field]
    # Built as raw JSON, because a client library refuses to encode a lone surrogate.
    content = json.dumps(body).replace("MARK", bad)

    response = client.post(path, content=content, headers={"Content-Type": "application/json"})

    assert response.status_code == 422


def test_validation_errors_do_not_repeat_the_input(client: TestClient) -> None:
    response = _register(client, password="hunter2")

    assert response.status_code == 422
    assert "hunter2" not in response.text


def test_database_errors_do_not_include_values() -> None:
    assert get_engine().hide_parameters


def test_parallel_guesses_cannot_exceed_the_limit(client: TestClient) -> None:
    _register(client)
    with ThreadPoolExecutor(20) as pool:
        attempts = pool.map(lambda _: _log_in(client, password="wrong-password"), range(20))
        codes = [response.status_code for response in attempts]

    assert codes.count(401) == 5
    assert codes.count(429) == 15


def test_sign_up_needs_the_invite_code_when_one_is_set(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    from pydantic import SecretStr

    from app.core.config import get_settings

    monkeypatch.setattr(get_settings(), "invite_code", SecretStr("open-sesame-123"))
    body = {"email": EMAIL, "password": PASSWORD}
    assert client.post("/auth/register", json=body).status_code == 403
    wrong = client.post("/auth/register", json=body | {"invite_code": "nope"})
    assert wrong.status_code == 403
    right = client.post("/auth/register", json=body | {"invite_code": "open-sesame-123"})
    assert right.status_code == 201


def test_sign_up_is_closed_outside_local_without_a_code(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.core.config import get_settings

    monkeypatch.setattr(get_settings(), "environment", "production")
    assert _register(client).status_code == 403
