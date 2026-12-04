import pytest

from bloompath.adapters.persistence.seed import build_database
from bloompath.adapters.persistence.sqlite_repository import SqliteCaseRepository


@pytest.fixture(scope="session")
def db_path(tmp_path_factory):
    path = tmp_path_factory.mktemp("db") / "bloompath.db"
    build_database(path)
    return path


@pytest.fixture
def repo(db_path):
    return SqliteCaseRepository(db_path)
