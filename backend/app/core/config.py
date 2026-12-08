"""Application settings, loaded from environment variables or backend/.env."""

from functools import lru_cache

from pydantic import SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_LOCAL_TOKEN_SECRET = "local-development-only-secret-do-not-deploy"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "personal-finance-ai"
    app_version: str = "0.1.0"
    environment: str = "local"

    # The application connects as a restricted role, so Row-Level Security applies to it.
    database_url: str = (
        "postgresql+psycopg://finance_app:local_app_password@localhost:5433/personal_finance"
    )
    # Owner connection, used only by Alembic. Matches infrastructure/docker-compose.yml.
    migration_database_url: str = (
        "postgresql+psycopg://finance_user:local_dev_password@localhost:5433/personal_finance"
    )

    # Origins allowed to call the API from a browser (the Next.js dev server).
    cors_origins: list[str] = ["http://localhost:3000"]

    # Signs session tokens. Must be replaced outside local development.
    token_secret: SecretStr = SecretStr(_LOCAL_TOKEN_SECRET)
    session_hours: int = 12
    # Sign-up needs this code. Locally, leaving it unset keeps sign-up open; anywhere else, unset
    # closes sign-up so a public site cannot be joined (and the assistant used) by strangers.
    invite_code: SecretStr | None = None

    # The assistant. Without a key here, the SDK also reads ANTHROPIC_API_KEY or `ant auth login`.
    anthropic_api_key: SecretStr | None = None
    assistant_model: str = "claude-opus-5-5"
    # Retry on a fallback model if the first declines a request for safety reasons.
    assistant_fallbacks: bool = True
    assistant_questions_per_hour: int = 40

    @property
    def is_local(self) -> bool:
        return self.environment == "local"

    @model_validator(mode="after")
    def require_real_secret_outside_local(self) -> "Settings":
        secret = self.token_secret.get_secret_value()
        if not self.is_local and (secret == _LOCAL_TOKEN_SECRET or len(secret) < 32):
            raise ValueError("TOKEN_SECRET must be a private value of at least 32 characters.")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
