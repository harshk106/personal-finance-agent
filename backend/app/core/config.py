"""Application settings, loaded from environment variables or backend/.env."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "personal-finance-ai"
    app_version: str = "0.1.0"
    environment: str = "local"

    # Matches infrastructure/docker-compose.yml. Wired to SQLAlchemy/Alembic on Day 2.
    database_url: str = (
        "postgresql+psycopg://finance_user:local_dev_password@localhost:5432/personal_finance"
    )

    # Origins allowed to call the API from a browser (the Next.js dev server).
    cors_origins: list[str] = ["http://localhost:3000"]


@lru_cache
def get_settings() -> Settings:
    return Settings()
