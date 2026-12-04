"""The Alembic migration is the single source of the schema; the ORM models must agree with it."""

from alembic.autogenerate import compare_metadata
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine

from bloompath.adapters.persistence.migrations_runner import alembic_config, upgrade_to_head
from bloompath.adapters.persistence.models import Base


def test_migrations_match_orm_models(tmp_path):
    url = f"sqlite:///{tmp_path / 'm.db'}"
    upgrade_to_head(url)
    engine = create_engine(url)
    with engine.connect() as conn:
        diff = compare_metadata(MigrationContext.configure(conn), Base.metadata)
    engine.dispose()
    assert diff == []


def test_seeded_database_is_at_head(db_path):
    head = ScriptDirectory.from_config(alembic_config(f"sqlite:///{db_path}")).get_current_head()
    engine = create_engine(f"sqlite:///{db_path}")
    with engine.connect() as conn:
        assert MigrationContext.configure(conn).get_current_revision() == head
    engine.dispose()
