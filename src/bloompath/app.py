"""Run with: uvicorn bloompath.app:create_app --factory"""

from fastapi import FastAPI

from bloompath.api.routes import router
from bloompath.composition import build_engine, ensure_database
from bloompath.infra.config import Settings, get_settings
from bloompath.infra.logging import configure_logging
from bloompath.ports.answer_engine import AnswerEngine


def create_app(settings: Settings | None = None, engine: AnswerEngine | None = None) -> FastAPI:
    settings = settings or get_settings()
    configure_logging()
    ensure_database(settings)

    app = FastAPI(
        title="BloomPath grounded Q&A",
        description="Ask questions about case-management records. Every answer is checked against the records it cites.",
        version="0.1.0",
    )
    app.state.engine = engine if engine is not None else build_engine(settings)
    app.include_router(router)
    return app
