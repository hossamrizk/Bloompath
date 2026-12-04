import pytest

from bloompath.adapters.persistence.database import create_readonly_engine
from bloompath.adapters.persistence.repositories import (
    ActivityRepository,
    CaseRepository,
    ClientRepository,
    NoteRepository,
    ProgramRepository,
    StaffRepository,
)
from bloompath.adapters.persistence.seed import build_database


@pytest.fixture(scope="session")
def db_path(tmp_path_factory):
    path = tmp_path_factory.mktemp("db") / "bloompath.db"
    build_database(path)
    return path


@pytest.fixture(scope="session")
def engine(db_path):
    engine = create_readonly_engine(db_path)
    yield engine
    engine.dispose()


@pytest.fixture
def clients(engine):
    return ClientRepository(engine)


@pytest.fixture
def staff(engine):
    return StaffRepository(engine)


@pytest.fixture
def programs(engine):
    return ProgramRepository(engine)


@pytest.fixture
def cases(engine):
    return CaseRepository(engine)


@pytest.fixture
def activities(engine):
    return ActivityRepository(engine)


@pytest.fixture
def notes(engine):
    return NoteRepository(engine)
