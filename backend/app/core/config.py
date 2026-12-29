from pathlib import Path
from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_ROOT_DIR = Path(__file__).resolve().parents[3]

# Values that have been published in this repository and therefore protect nothing.
_PUBLIC_SECRET_KEYS = {"change-me-to-a-secure-random-string-in-production"}
_MIN_SECRET_KEY_LENGTH = 32


class Settings(BaseSettings):
    """Application settings loaded from environment variables or .env files."""

    model_config = SettingsConfigDict(
        env_file=(str(_ROOT_DIR / ".env"), ".env"),
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
        hide_input_in_errors=True,
    )

    PROJECT_NAME: str = "OperantOS API"
    VERSION: str = "0.1.0"
    API_V1_PREFIX: str = "/api/v1"

    ENVIRONMENT: str = "development"
    SECRET_KEY: str = Field(default="", validate_default=True)
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    JWT_ALGORITHM: str = "HS256"

    DATABASE_URL: str = (
        "postgresql+psycopg://operantos:operantos_dev_password@127.0.0.1:5433/operantos"
    )
    REDIS_URL: str = "redis://localhost:6379/0"

    @field_validator("SECRET_KEY")
    @classmethod
    def _require_private_secret(cls, value: str) -> str:
        if value in _PUBLIC_SECRET_KEYS or len(value) < _MIN_SECRET_KEY_LENGTH:
            raise ValueError(
                f"SECRET_KEY must be a private random string of at least "
                f"{_MIN_SECRET_KEY_LENGTH} characters. Generate one with: "
                'python -c "import secrets; print(secrets.token_urlsafe(48))"'
            )
        return value

    @property
    def sync_database_url(self) -> str:
        """Normalize Postgres URLs to use the psycopg3 synchronous driver."""
        url = self.DATABASE_URL
        if url.startswith("postgresql+asyncpg://"):
            return url.replace("postgresql+asyncpg://", "postgresql+psycopg://", 1)
        if url.startswith("postgresql://"):
            return url.replace("postgresql://", "postgresql+psycopg://", 1)
        return url


settings = Settings()
