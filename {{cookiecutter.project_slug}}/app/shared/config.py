{% if cookiecutter.__password %}
import datetime
{% endif %}
import functools
import typing

import pydantic
from pydantic_settings import BaseSettings, SettingsConfigDict

LogFormat = typing.Literal["console", "json"]

MIN_JWT_SECRET_BYTES = 32


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        extra="ignore",
        env_file=".env",
    )

    log_level: str = "INFO"
    log_format: LogFormat = "console"
    # How long `GET /ready` waits for the database before it answers 503.
    ready_timeout_seconds: float = 2

    # JSON list in the environment, e.g. CORS_ORIGINS='["https://app.example.com"]'.
    cors_origins: list[str] = []
    # Off unless asked for: `/docs` maps the whole API for anyone. `.env.example` turns it on.
    docs_enabled: bool = False

    configcat_sdk: pydantic.SecretStr
    configcat_poll_interval_seconds: int = 300

    database_url: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/{{ cookiecutter.__project_snake }}"

    # HS256 is only as strong as its key: at least 32 bytes (`openssl rand -hex 32`).
    jwt_secret: pydantic.SecretStr
    jwt_algorithm: str = "HS256"
    jwt_access_token_ttl_minutes: int = 30
    jwt_refresh_token_ttl_minutes: int = 30 * 24 * 60
{% if cookiecutter.__password %}

    # Password guessing: an email takes this many failed logins per window, then waits it out.
    # Windows take seconds or ISO 8601 (`PT15M`).
    auth_login_limit: int = 5
    auth_login_window: datetime.timedelta = datetime.timedelta(minutes=15)
    # Mass sign-ups (and probing which emails are registered): this many per window, app-wide.
    auth_signup_limit: int = 30
    auth_signup_window: datetime.timedelta = datetime.timedelta(hours=1)
{% endif %}
{% if cookiecutter.__google %}

    google_client_id: str
    google_client_secret: pydantic.SecretStr
    google_redirect_uri: str = "http://localhost:8000/auth/google/callback"
    google_authorization_url: str = "https://accounts.google.com/o/oauth2/v2/auth"
    google_token_url: str = "https://oauth2.googleapis.com/token"
    google_jwks_url: str = "https://www.googleapis.com/oauth2/v3/certs"
    google_issuers: list[str] = ["https://accounts.google.com", "accounts.google.com"]
    google_timeout_seconds: float = 10
{% endif %}

    @pydantic.field_validator("jwt_secret")
    @classmethod
    def _long_enough(cls, secret: pydantic.SecretStr) -> pydantic.SecretStr:
        if len(secret.get_secret_value().encode()) < MIN_JWT_SECRET_BYTES:
            raise ValueError(f"must be at least {MIN_JWT_SECRET_BYTES} bytes")
        return secret


@functools.cache
def get_settings() -> Settings:
    return Settings()
