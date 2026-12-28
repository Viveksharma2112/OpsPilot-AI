from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[3] / ".env",
        env_prefix="OPSPILOT_",
        extra="ignore",
    )
    environment: str = "development"
    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]
    llm_provider: Literal["deterministic_mock", "gemini"] = "deterministic_mock"
    gemini_api_key: SecretStr | None = Field(default=None, validation_alias="GEMINI_API_KEY",
                                           exclude=True, repr=False)
    gemini_model: Literal["gemini-3.5-flash-lite"] = "gemini-3.5-flash-lite"
    llm_timeout: float = Field(default=20, ge=1, le=30)
    llm_retries: int = Field(default=1, ge=0, le=2)
    llm_max_requests: int = Field(default=50, ge=1, le=100)
    persistence_backend: Literal["memory", "postgresql"] = "memory"
    database_url: str | None = Field(default=None, validation_alias="DATABASE_URL", repr=False,
                                   exclude=True)
    database_pool_size: int = Field(default=5, ge=1, le=20)
    database_max_overflow: int = Field(default=5, ge=0, le=20)
    metric_retention: int = Field(default=2400, ge=100, le=100000)
    stream_heartbeat_seconds: int = Field(default=15, ge=5, le=60)
    data_dir: Path = Path(__file__).resolve().parents[3] / ".data"
    auth_secret: SecretStr = Field(default=SecretStr("development-only-change-this-secret-32chars"),
                                   exclude=True, repr=False)
    admin_setup_token: SecretStr | None = Field(default=None, exclude=True, repr=False)
    access_token_minutes: int = Field(default=15, ge=5, le=60)
    refresh_token_days: int = Field(default=7, ge=1, le=30)

    @field_validator("data_dir")
    @classmethod
    def workspace_storage(cls, value: Path) -> Path:
        root = Path(__file__).resolve().parents[3]
        resolved = (root / value).resolve()
        if not resolved.is_relative_to(root / ".data"):
            raise ValueError("Storage must be inside the workspace .data directory")
        return resolved


@lru_cache
def get_settings() -> Settings:
    return Settings()
