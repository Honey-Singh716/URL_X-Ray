import json
from functools import lru_cache
from typing import List, Union

from pydantic import AliasChoices, Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application configuration loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "URL X-RAY"
    app_version: str = "0.1.0"
    environment: str = Field(
        default="development",
        validation_alias=AliasChoices("environment", "app_env"),
    )
    debug: bool = False
    api_prefix: str = "/api"

    cors_origins: Union[List[str], str] = Field(
        default_factory=lambda: ["http://localhost:5173", "http://127.0.0.1:5173"]
    )

    database_url: str = "sqlite+aiosqlite:///./url_xray.db"

    dns_timeout_seconds: float = 5.0
    tcp_timeout_seconds: float = 5.0
    tls_timeout_seconds: float = 5.0
    http_timeout_seconds: float = Field(
        default=10.0,
        validation_alias=AliasChoices("http_timeout_seconds", "request_timeout"),
    )
    max_redirects: int = 5
    max_response_bytes: int = Field(
        default=1_048_576,
        validation_alias=AliasChoices("max_response_bytes", "max_response_size"),
    )
    max_concurrent_investigations: int = 10
    allowed_ports: Union[List[int], str] = Field(default_factory=lambda: [80, 443])

    @field_validator("database_url", mode="after")
    @classmethod
    def ensure_async_sqlite_driver(cls, value: str) -> str:
        if value.startswith("sqlite:///"):
            return value.replace("sqlite:///", "sqlite+aiosqlite:///", 1)
        return value

    @field_validator("cors_origins", mode="after")
    @classmethod
    def parse_cors_origins(cls, value: Union[List[str], str]) -> List[str]:
        if isinstance(value, str):
            stripped = value.strip()
            if stripped.startswith("["):
                parsed = json.loads(stripped)
                return [str(origin).strip() for origin in parsed if str(origin).strip()]
            return [origin.strip() for origin in stripped.split(",") if origin.strip()]
        return [str(origin).strip() for origin in value if str(origin).strip()]

    @field_validator("allowed_ports", mode="after")
    @classmethod
    def parse_allowed_ports(cls, value: Union[List[int], str]) -> List[int]:
        if isinstance(value, str):
            stripped = value.strip()
            if stripped.startswith("["):
                parsed = json.loads(stripped)
                return [int(port) for port in parsed]
            return [int(port.strip()) for port in stripped.split(",") if port.strip()]
        return [int(port) for port in value]


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
