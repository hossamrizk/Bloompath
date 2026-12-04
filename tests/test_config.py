from datetime import date
from pathlib import Path

from bloompath.config import Settings


def test_defaults():
    s = Settings.from_env({})
    assert s.today == date(2026, 11, 30)
    assert s.max_iterations == 6 and s.max_rows == 50
    assert s.llm_api_key is None
    assert s.db_path == Path("data/bloompath.db")
    assert s.llm_base_url == "https://api.openai.com/v1"
    assert s.llm_model == "gpt-4o-mini"


def test_overrides():
    s = Settings.from_env(
        {"BLOOMPATH_TODAY": "2026-01-15", "LLM_API_KEY": "k", "BLOOMPATH_MAX_ROWS": "5"}
    )
    assert s.today == date(2026, 1, 15) and s.llm_api_key == "k" and s.max_rows == 5


def test_blank_api_key_is_none():
    assert Settings.from_env({"LLM_API_KEY": "  "}).llm_api_key is None
