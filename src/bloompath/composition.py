from bloompath.adapters.langgraph_agent.engine import LangGraphAnswerEngine
from bloompath.adapters.llm.factory import build_llm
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
from bloompath.application.tools import ToolService
from bloompath.infra.config import Settings
from bloompath.ports.answer_engine import AnswerEngine
from bloompath.ports.repositories import Repositories


def ensure_database(settings: Settings) -> None:
    """Create and seed the database on first run; never overwrite an existing file."""
    if not settings.db_path.exists():
        build_database(settings.db_path)


def build_tool_service(settings: Settings) -> ToolService:
    engine = create_readonly_engine(settings.db_path)
    repos = Repositories(
        clients=ClientRepository(engine),
        staff=StaffRepository(engine),
        programs=ProgramRepository(engine),
        cases=CaseRepository(engine),
        activities=ActivityRepository(engine),
        notes=NoteRepository(engine),
    )
    return ToolService(repos, today=settings.today, max_rows=settings.max_rows)


def build_engine(settings: Settings) -> AnswerEngine | None:
    """The real answer engine, or None when no LLM key is configured."""
    if settings.llm_api_key is None:
        return None
    return LangGraphAnswerEngine(build_llm(settings), build_tool_service(settings), settings.max_iterations)
