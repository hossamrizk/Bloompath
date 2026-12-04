"""Alembic environment. The DB URL comes from the caller's config, else from Settings."""

from logging.config import fileConfig

from alembic import context
from sqlalchemy import create_engine, pool

from bloompath.adapters.persistence.models import Base

config = context.config
if config.config_file_name is not None:  # only when run via the alembic CLI
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def _url() -> str:
    url = config.get_main_option("sqlalchemy.url")
    if url:
        return url
    from bloompath.infra.config import get_settings

    return f"sqlite:///{get_settings().db_path}"


def run_migrations_offline() -> None:
    context.configure(url=_url(), target_metadata=target_metadata, literal_binds=True, render_as_batch=True)
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    engine = create_engine(_url(), poolclass=pool.NullPool)
    with engine.connect() as connection:
        # batch mode: SQLite can't ALTER most constraints in place
        context.configure(connection=connection, target_metadata=target_metadata, render_as_batch=True)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
