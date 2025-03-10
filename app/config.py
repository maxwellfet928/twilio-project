"""Application settings, loaded from environment / .env."""
from __future__ import annotations

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: str = "local"
    log_level: str = "INFO"
    public_base_url: str = "https://doorline.example.com"

    database_url: str = "postgresql+psycopg://doorline:doorline@localhost:5432/doorline"

    twilio_account_sid: str = ""
    twilio_auth_token: str = ""
    twilio_default_messaging_service_sid: str = ""

    # Signature validation is fail-closed by default. The only place this is
    # flipped off is unit tests that construct requests without a real token.
    twilio_validate_signature: bool = True
    webhook_max_skew_seconds: int = Field(default=300, ge=30, le=3600)

    @property
    def is_production(self) -> bool:
        return self.app_env.lower() in {"prod", "production"}


@lru_cache
def get_settings() -> Settings:
    return Settings()
