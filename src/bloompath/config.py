"""Runtime configuration, read only from environment variables."""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    db_path: Path
    today: date
    llm_base_url: str
    llm_api_key: str | None
    llm_model: str
    max_iterations: int
    max_rows: int

    @classmethod
    def from_env(cls, env: Mapping[str, str] = os.environ) -> Settings:
        api_key = env.get("LLM_API_KEY", "").strip() or None
        return cls(
            db_path=Path(env.get("BLOOMPATH_DB_PATH", "data/bloompath.db")),
            today=date.fromisoformat(env.get("BLOOMPATH_TODAY", "2026-11-30")),
            llm_base_url=env.get("LLM_BASE_URL", "https://api.openai.com/v1"),
            llm_api_key=api_key,
            llm_model=env.get("LLM_MODEL", "gpt-4o-mini"),
            max_iterations=int(env.get("BLOOMPATH_MAX_ITERATIONS", "6")),
            max_rows=int(env.get("BLOOMPATH_MAX_ROWS", "50")),
        )
