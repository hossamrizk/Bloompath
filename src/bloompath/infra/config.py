"""Runtime configuration.

Read from environment variables (and a local `.env`, if present). Settings are
loaded by the composition root and passed in explicitly; nothing reads them at
import time.
"""

from __future__ import annotations

from datetime import date
from functools import lru_cache
from pathlib import Path

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore",  # .env may also hold LangSmith/Studio keys
        populate_by_name=True,
        frozen=True,
    )

    db_path: Path = Field(Path("data/bloompath.db"), validation_alias="BLOOMPATH_DB_PATH")
    today: date = Field(date(2026, 11, 30), validation_alias="BLOOMPATH_TODAY")

    llm_base_url: str = Field("https://api.openai.com/v1", validation_alias="LLM_BASE_URL")
    llm_api_key: SecretStr | None = Field(None, validation_alias="LLM_API_KEY")
    llm_model: str = Field("gpt-4o-mini", validation_alias="LLM_MODEL")

    max_iterations: int = Field(6, ge=1, le=20, validation_alias="BLOOMPATH_MAX_ITERATIONS")
    max_rows: int = Field(50, ge=1, le=500, validation_alias="BLOOMPATH_MAX_ROWS")

    @field_validator("llm_api_key", mode="before")
    @classmethod
    def _blank_key_is_unset(cls, value: object) -> object:
        if isinstance(value, str) and not value.strip():
            return None
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()
