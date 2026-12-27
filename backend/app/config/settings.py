from typing import Literal
from urllib.parse import quote, urlsplit

from pydantic import Field, SecretStr, ValidationError, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict, SettingsError
from sqlalchemy import URL, make_url
from sqlalchemy.exc import ArgumentError


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore",
        env_ignore_empty=True,
        hide_input_in_errors=True,
    )

    app_env: Literal["development", "test", "production"] = "development"
    public_origin: str = "http://127.0.0.1:3000"
    postgres_host: str = "127.0.0.1"
    postgres_password: SecretStr | None = None
    redis_host: str = "127.0.0.1"
    redis_password: SecretStr | None = None
    database_url: SecretStr | None = None
    redis_url: SecretStr | None = None
    trust_gateway: bool = False
    node_id: str = Field("local", pattern=r"^[A-Za-z0-9_-]{1,32}$")
    pool_size: int = Field(5, ge=1, le=50)
    dependency_timeout: float = Field(2, ge=0.1, le=10)
    vapid_private_key: SecretStr | None = None
    vapid_public_key: str = ""
    vapid_contact: str = ""

    @property
    def push_enabled(self) -> bool:
        return bool(
            self.vapid_private_key
            and self.vapid_public_key
            and self.vapid_contact.startswith("mailto:")
        )

    gemini_api_key: SecretStr | None = None
    gemini_model: str = ""
    ai_timeout_seconds: int = Field(12, ge=1, le=60)
    ai_attempts: int = Field(1, ge=1, le=3)

    @property
    def ai_configured(self) -> bool:
        return bool(
            self.gemini_api_key
            and self.gemini_api_key.get_secret_value().strip()
            and self.gemini_model.strip().removeprefix("models/")
        )

    @property
    def db(self) -> URL:
        if self.database_url:
            url = make_url(self.database_url.get_secret_value())
            if url.drivername not in {"postgres", "postgresql", "postgresql+asyncpg"}:
                raise ValueError("Invalid PostgreSQL scheme")
            return url.set(drivername="postgresql+asyncpg")
        return URL.create(
            "postgresql+asyncpg",
            username="krikbuzz",
            password=self.postgres_password.get_secret_value()
            if self.postgres_password
            else None,
            host=self.postgres_host,
            database="krikbuzz",
        )

    @property
    def cache(self) -> str:
        if self.redis_url:
            return self.redis_url.get_secret_value()
        password = self.redis_password.get_secret_value() if self.redis_password else ""
        auth = f":{quote(password, safe='')}@" if password else ""
        return f"redis://{auth}{self.redis_host}:6379/0"

    @model_validator(mode="after")
    def check_endpoints(self) -> "Settings":
        origin = urlsplit(self.public_origin)
        if (
            origin.scheme not in {"https", "http"}
            or not origin.hostname
            or origin.username is not None
            or origin.port == 0
            or self.public_origin != f"{origin.scheme}://{origin.netloc}"
            or any(c.isspace() for c in self.public_origin)
        ):
            raise ValueError("Invalid public origin")
        try:
            db = self.db
        except ArgumentError:
            raise ValueError("Invalid database URL") from None
        cache = urlsplit(self.cache)
        if not db.host or not db.database or not db.password or db.port == 0:
            raise ValueError("PostgreSQL host, database and password required")
        if (
            cache.scheme not in {"redis", "rediss"}
            or not cache.hostname
            or cache.port == 0
            or not cache.password
        ):
            raise ValueError("Redis endpoint and password required")
        if self.app_env == "production" and (
            origin.scheme != "https" or min(len(cache.password), len(db.password)) < 16
        ):
            raise ValueError("Production requires HTTPS and strong passwords")
        return self


def load_settings() -> Settings:
    try:
        return Settings()
    except (ValidationError, SettingsError):
        raise RuntimeError("Invalid backend settings. Check backend/.env") from None
