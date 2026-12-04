"""Database fixtures. Tests that use them are skipped when PostgreSQL is not running."""

from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.engine import URL, make_url
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from alembic import command
from app.api.routes.auth import login_limiter
from app.core.config import get_settings
from app.db.session import get_db
from app.main import app

BACKEND_DIR = Path(__file__).resolve().parents[1]
TEST_DATABASE = "personal_finance_test"


def _owner_url(database: str) -> URL:
    return make_url(get_settings().migration_database_url).set(database=database)


@pytest.fixture(scope="session")
def database() -> None:
    engine = create_engine(_owner_url("postgres"), connect_args={"connect_timeout": 5})
    try:
        with engine.connect():
            pass
    except OperationalError:
        pytest.skip("PostgreSQL is not running (docker compose up -d in infrastructure/)")
    finally:
        engine.dispose()


@pytest.fixture(scope="session")
def alembic_config(database: None) -> Iterator[Config]:
    """A freshly migrated throwaway database, so tests never touch development data."""
    admin = create_engine(_owner_url("postgres"), isolation_level="AUTOCOMMIT")
    drop = text(f"DROP DATABASE IF EXISTS {TEST_DATABASE} WITH (FORCE)")
    with admin.connect() as connection:
        connection.execute(drop)
        connection.execute(text(f"CREATE DATABASE {TEST_DATABASE}"))

    config = Config(str(BACKEND_DIR / "alembic.ini"))
    url = _owner_url(TEST_DATABASE).render_as_string(hide_password=False)
    config.set_main_option("sqlalchemy.url", url.replace("%", "%%"))
    command.upgrade(config, "head")
    yield config

    with admin.connect() as connection:
        connection.execute(drop)
    admin.dispose()


@pytest.fixture(scope="session")
def app_engine(alembic_config: Config) -> Iterator[Engine]:
    """Connects to the test database as the restricted application role."""
    engine = create_engine(make_url(get_settings().database_url).set(database=TEST_DATABASE))
    yield engine
    engine.dispose()


@pytest.fixture(scope="session")
def owner_engine(alembic_config: Config) -> Iterator[Engine]:
    engine = create_engine(_owner_url(TEST_DATABASE))
    yield engine
    engine.dispose()


@pytest.fixture
def client(app_engine: Engine, owner_engine: Engine) -> Iterator[TestClient]:
    """The API wired to the test database. All users are removed afterwards."""

    def test_db() -> Iterator[Session]:
        with Session(app_engine, expire_on_commit=False) as session:
            yield session

    app.dependency_overrides[get_db] = test_db
    login_limiter.reset()
    yield TestClient(app)
    app.dependency_overrides.clear()
    with owner_engine.begin() as connection:
        connection.execute(text("TRUNCATE users CASCADE"))
