"""Application settings, read from environment variables (and a local .env file in development).

Secrets (DB_PASSWORD, JWT_SECRET) are SecretStr so they never appear in reprs or logs.
"""

from functools import lru_cache

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    environment: str = Field(default="development", alias="ENVIRONMENT")

    db_host: str = Field(default="", alias="DB_HOST")
    db_port: int = Field(default=5432, alias="DB_PORT")
    db_name: str = Field(default="postgres", alias="DB")
    db_user: str = Field(default="", alias="DB_USER")
    db_password: SecretStr = Field(default=SecretStr(""), alias="DB_PASSWORD")
    db_sslmode: str = Field(default="require", alias="DB_SSLMODE")
    db_pool_size: int = Field(default=5, alias="DB_POOL_SIZE")
    db_max_overflow: int = Field(default=5, alias="DB_MAX_OVERFLOW")
    #: Tests only: a full SQLAlchemy URL (e.g. sqlite) that replaces the PostgreSQL settings.
    database_url_override: str | None = Field(default=None, alias="DATABASE_URL_OVERRIDE")

    jwt_secret: SecretStr = Field(default=SecretStr(""), alias="JWT_SECRET")
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = Field(default=15, alias="ACCESS_TOKEN_MINUTES")
    refresh_token_days: int = Field(default=30, alias="REFRESH_TOKEN_DAYS")

    cors_origins: str = Field(default="", alias="CORS_ORIGINS")

    @model_validator(mode="after")
    def _require_secret_in_production(self) -> "Settings":
        if self.environment == "production" and len(self.jwt_secret.get_secret_value()) < 32:
            raise ValueError("JWT_SECRET must be set to at least 32 characters in production.")
        return self

    @property
    def is_database_configured(self) -> bool:
        return bool(
            self.database_url_override or (self.db_host and self.db_user and self.db_password.get_secret_value())
        )

    @property
    def database_url(self) -> URL | str:
        """Built with URL.create so special characters in the password are escaped. Never log this value."""
        if self.database_url_override:
            return self.database_url_override
        return URL.create(
            "postgresql+psycopg",
            username=self.db_user,
            password=self.db_password.get_secret_value(),
            host=self.db_host,
            port=self.db_port,
            database=self.db_name,
            query={"sslmode": self.db_sslmode},
        )

    @property
    def uses_transaction_pooler(self) -> bool:
        return self.db_port == 6543

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
