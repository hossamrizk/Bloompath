from datetime import date
from pathlib import Path

import pytest
from pydantic import SecretStr

from bloompath.infra.config import Settings, get_settings

ENV_VARS = [
    "BLOOMPATH_DB_PATH", "BLOOMPATH_TODAY", "LLM_BASE_URL", "LLM_API_KEY",
    "LLM_MODEL", "BLOOMPATH_MAX_ITERATIONS", "BLOOMPATH_MAX_ROWS",
]


@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    for name in ENV_VARS:
        monkeypatch.delenv(name, raising=False)


def test_defaults():
    s = Settings(_env_file=None)
    assert s.today == date(2026, 11, 30)
    assert s.max_iterations == 6 and s.max_rows == 50
    assert s.llm_api_key is None
    assert s.db_path == Path("data/bloompath.db")
    assert s.llm_base_url == "https://api.openai.com/v1"
    assert s.llm_model == "gpt-4o-mini"


def test_reads_env_var_names(monkeypatch):
    monkeypatch.setenv("BLOOMPATH_TODAY", "2026-01-15")
    monkeypatch.setenv("LLM_API_KEY", "sk-test")
    monkeypatch.setenv("BLOOMPATH_MAX_ROWS", "5")
    s = Settings(_env_file=None)
    assert s.today == date(2026, 1, 15) and s.max_rows == 5
    assert s.llm_api_key.get_secret_value() == "sk-test"


def test_api_key_is_secret():
    s = Settings(_env_file=None, llm_api_key="sk-test")
    assert isinstance(s.llm_api_key, SecretStr)
    assert "sk-test" not in repr(s)


def test_blank_api_key_is_none(monkeypatch):
    monkeypatch.setenv("LLM_API_KEY", "  ")
    assert Settings(_env_file=None).llm_api_key is None


def test_unknown_env_file_entries_are_ignored(tmp_path):
    env = tmp_path / ".env"
    env.write_text("LANGSMITH_API_KEY=x\nBLOOMPATH_MAX_ROWS=7\n")
    assert Settings(_env_file=env).max_rows == 7


def test_invalid_value_fails_fast(monkeypatch):
    monkeypatch.setenv("BLOOMPATH_MAX_ITERATIONS", "lots")
    with pytest.raises(ValueError):
        Settings(_env_file=None)


def test_get_settings_is_cached():
    assert get_settings() is get_settings()


@pytest.mark.parametrize(
    "name,value",
    [
        ("BLOOMPATH_MAX_ROWS", "0"),
        ("BLOOMPATH_MAX_ROWS", "501"),
        ("BLOOMPATH_MAX_ITERATIONS", "0"),
        ("BLOOMPATH_MAX_ITERATIONS", "21"),
    ],
)
def test_out_of_range_limits_rejected(monkeypatch, name, value):
    monkeypatch.setenv(name, value)
    with pytest.raises(ValueError):
        Settings(_env_file=None)
