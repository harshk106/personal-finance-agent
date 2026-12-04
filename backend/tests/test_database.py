from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.db.session import get_db, get_engine
from app.main import app

client = TestClient(app)


def _unreachable_db() -> Iterator[Session]:
    # Port 1 has no listener, so connecting fails with a real driver error.
    engine = create_engine(
        "postgresql+psycopg://nobody:nothing@127.0.0.1:1/none",
        connect_args={"connect_timeout": 2},
    )
    with Session(engine) as session:
        yield session
    engine.dispose()


@pytest.fixture
def database() -> None:
    """Skip tests that need the Docker Postgres when it is not running."""
    try:
        with get_engine().connect():
            pass
    except OperationalError:
        pytest.skip("PostgreSQL is not running (docker compose up -d in infrastructure/)")


def test_database_health_reports_unreachable() -> None:
    app.dependency_overrides[get_db] = _unreachable_db
    try:
        response = client.get("/health/db")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 503
    assert response.json() == {"status": "unhealthy", "database": "unreachable"}


def test_database_health_reports_reachable(database: None) -> None:
    response = client.get("/health/db")

    assert response.status_code == 200
    assert response.json() == {"status": "healthy", "database": "reachable"}


def test_connects_to_the_project_database(database: None) -> None:
    with get_engine().connect() as connection:
        assert connection.execute(text("SELECT current_database()")).scalar_one() == (
            "personal_finance"
        )
