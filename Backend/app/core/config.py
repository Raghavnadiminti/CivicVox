from __future__ import annotations

from functools import lru_cache
from urllib.parse import urlparse, urlunparse
from typing import Annotated

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables and .env."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = Field(default="Municipal Complaint Platform API")
    app_version: str = Field(default="1.0.0")
    env: str = Field(default="development")
    log_level: str = Field(default="INFO")
    host: str = Field(default="127.0.0.1")
    port: int = Field(default=8000, ge=1, le=65535)

    database_url: str = Field(
        default="postgresql+asyncpg://postgres:postgres@localhost:5432/municipal_complaints"
    )
    database_pool_size: int = Field(default=5, ge=1, le=100)
    database_timeout_seconds: float = Field(default=5.0, ge=0.5, le=60.0)

    duplicate_window_seconds: int = Field(default=300, ge=0, le=86400)

    livekit_url: str = Field(default="")
    livekit_api_key: str = Field(default="")
    livekit_api_secret: str = Field(default="")

    cors_origins: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: ["http://localhost:5173", "http://localhost:3000"]
    )

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _parse_cors_origins(cls, value: object) -> list[str]:
        if isinstance(value, str):
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        if isinstance(value, list):
            return [str(origin).strip() for origin in value if str(origin).strip()]
        return ["http://localhost:5173", "http://localhost:3000"]

    def safe_database_url(self) -> str:
        """Return a database URL with embedded credentials redacted."""
        parsed = urlparse(self.database_url)
        if parsed.username or parsed.password:
            host = parsed.hostname or "localhost"
            port = f":{parsed.port}" if parsed.port else ""
            netloc = f"***:***@{host}{port}"
            return urlunparse(parsed._replace(netloc=netloc))
        return self.database_url


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
