import uuid
from datetime import date

import pytest
from fastapi.testclient import TestClient

from bloompath.app import create_app
from bloompath.domain.models import AnswerResponse, QueryCitation
from bloompath.infra.config import Settings
from bloompath.ports.answer_engine import AnswerEngineUnavailable

ANSWER = AnswerResponse(
    status="answered",
    answer="Sara Ahmed has 3 open cases.",
    citations=[QueryCitation(trace_step=0)],
)


class StubEngine:
    def __init__(self, response=ANSWER, error=None):
        self.response = response
        self.error = error
        self.calls = []

    def answer(self, question, thread_id):
        self.calls.append((question, thread_id))
        if self.error:
            raise self.error
        return self.response


@pytest.fixture
def settings(tmp_path):
    return Settings(_env_file=None, db_path=tmp_path / "app.db", today=date(2026, 11, 30), llm_api_key=None)


@pytest.fixture
def stub():
    return StubEngine()


@pytest.fixture
def client(settings, stub):
    return TestClient(create_app(settings, engine=stub))


def test_ask_returns_engine_response(client, stub):
    body = client.post("/api/ask", json={"question": "How many open cases does Sara have?"}).json()
    assert body["status"] == "answered"
    assert body["answer"] == "Sara Ahmed has 3 open cases."
    assert body["citations"] == [{"kind": "query", "trace_step": 0}]
    assert stub.calls[0][0] == "How many open cases does Sara have?"


def test_question_is_stripped(client, stub):
    client.post("/api/ask", json={"question": "  Hi  "})
    assert stub.calls[0][0] == "Hi"


def test_thread_id_generated_and_reused(client, stub):
    first = client.post("/api/ask", json={"question": "Hi"}).json()
    thread_id = first["thread_id"]
    assert uuid.UUID(thread_id).version == 4
    second = client.post("/api/ask", json={"question": "And now?", "thread_id": thread_id}).json()
    assert second["thread_id"] == thread_id
    assert stub.calls[1] == ("And now?", thread_id)


@pytest.mark.parametrize(
    "payload",
    [
        {"question": "   "},
        {"question": "x" * 1001},
        {"question": "Hi", "thread_id": "x" * 101},
        {"question": "Hi", "thread_id": "bad id with spaces"},
        {"question": "Hi", "extra": "field"},
        {},
    ],
)
def test_invalid_requests_422(client, stub, payload):
    assert client.post("/api/ask", json=payload).status_code == 422
    assert stub.calls == []


def test_engine_unavailable_503(settings):
    client = TestClient(create_app(settings, engine=StubEngine(error=AnswerEngineUnavailable("down"))))
    response = client.post("/api/ask", json={"question": "Hi"})
    assert response.status_code == 503
    assert response.json() == {"detail": "Answering service unavailable"}


def test_no_api_key_503(settings):
    client = TestClient(create_app(settings))
    response = client.post("/api/ask", json={"question": "Hi"})
    assert response.status_code == 503
    assert response.json() == {"detail": "LLM not configured: set LLM_API_KEY"}
    assert client.get("/healthz").json() == {"status": "ok", "llm_configured": False}


def test_health_with_engine(client):
    assert client.get("/healthz").json() == {"status": "ok", "llm_configured": True}


def test_create_app_builds_missing_database(settings):
    create_app(settings, engine=StubEngine())
    assert settings.db_path.exists()


def test_openapi_documents_ask(client):
    schema = client.get("/openapi.json").json()
    assert "/api/ask" in schema["paths"]
