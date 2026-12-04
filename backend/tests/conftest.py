"""Database fixtures. Tests that use them are skipped when PostgreSQL is not running."""

from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic.config import Config
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.engine import URL, make_url
from sqlalchemy.exc import OperationalError

from alembic import command
from app.core.config import get_settings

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
