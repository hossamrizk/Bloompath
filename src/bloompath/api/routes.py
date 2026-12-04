from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Request, status

from bloompath.api.schemas import AskRequest, AskResponse, HealthResponse
from bloompath.ports.answer_engine import AnswerEngine, AnswerEngineUnavailable

router = APIRouter()


def get_engine(request: Request) -> AnswerEngine:
    engine = request.app.state.engine
    if engine is None:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "LLM not configured: set LLM_API_KEY")
    return engine


@router.post("/api/ask", response_model=AskResponse)
def ask(body: AskRequest, engine: AnswerEngine = Depends(get_engine)) -> AskResponse:
    """Answer a question from the case records, with citations, or ask for clarification, or refuse."""
    thread_id = body.thread_id or str(uuid4())
    try:
        response = engine.answer(body.question, thread_id)
    except AnswerEngineUnavailable as error:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Answering service unavailable") from error
    return AskResponse(**response.model_dump(), thread_id=thread_id)


@router.get("/healthz", response_model=HealthResponse)
def health(request: Request) -> HealthResponse:
    return HealthResponse(status="ok", llm_configured=request.app.state.engine is not None)
