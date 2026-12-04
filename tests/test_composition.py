from datetime import date

from bloompath.composition import build_tool_service, ensure_database
from bloompath.infra.config import Settings


def settings_for(tmp_path, **overrides):
    return Settings(_env_file=None, db_path=tmp_path / "app.db", today=date(2026, 11, 30), **overrides)


def test_ensure_database_creates_missing_file(tmp_path):
    settings = settings_for(tmp_path)
    ensure_database(settings)
    assert settings.db_path.exists()


def test_ensure_database_keeps_existing_file(tmp_path):
    settings = settings_for(tmp_path)
    ensure_database(settings)
    before = settings.db_path.stat().st_mtime_ns
    ensure_database(settings)
    assert settings.db_path.stat().st_mtime_ns == before


def test_build_tool_service_reads_settings(tmp_path):
    settings = settings_for(tmp_path, max_rows=2)
    ensure_database(settings)
    tools = build_tool_service(settings)
    assert tools.today == date(2026, 11, 30)
    result = tools.dispatch("find_cases", {}, step=0)
    assert len(result.records) == 2 and result.truncated
