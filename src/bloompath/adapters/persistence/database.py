from pathlib import Path

from sqlalchemy import Engine, create_engine


def create_readonly_engine(db_path: Path) -> Engine:
    """Engine over an existing SQLite file opened in read-only mode; any write fails at the driver."""
    return create_engine(
        f"sqlite:///file:{Path(db_path)}?mode=ro&uri=true",
        connect_args={"check_same_thread": False},
    )
