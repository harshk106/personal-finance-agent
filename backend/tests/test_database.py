from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.main import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def _reset_overrides() -> Iterator[None]:
    yield
    app.dependency_overrides.clear()


def test_database_health_reports_unreachable() -> None:
    # Port 1 has no listener, so connecting fails with a real driver error.
    engine = create_engine(
        "postgresql+psycopg://nobody:nothing@127.0.0.1:1/none",
        connect_args={"connect_timeout": 2},
    )

    def unreachable_db() -> Iterator[Session]:
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_db] = unreachable_db
    response = client.get("/health/db")

    assert response.status_code == 503
    assert response.json() == {"status": "unhealthy", "database": "unreachable"}


def test_database_health_reports_reachable(app_engine: Engine) -> None:
    def test_db() -> Iterator[Session]:
        with Session(app_engine) as session:
            yield session

    app.dependency_overrides[get_db] = test_db
    response = client.get("/health/db")

    assert response.status_code == 200
    assert response.json() == {"status": "healthy", "database": "reachable"}


def test_application_connects_without_superuser_rights(app_engine: Engine) -> None:
    query = text("SELECT rolsuper, rolbypassrls FROM pg_roles WHERE rolname = current_user")
    with app_engine.connect() as connection:
        assert connection.execute(query).one() == (False, False)
