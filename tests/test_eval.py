import json
from collections import Counter
from pathlib import Path

import pytest

from bloompath.domain.models import (
    AnswerResponse,
    Clarification,
    ClarificationOption,
    QueryCitation,
    Record,
    RecordCitation,
    TraceStep,
)
from bloompath.eval import EvalCase, load_cases, main, render, run_cases, score
from bloompath.infra.config import Settings
from bloompath.ports.answer_engine import AnswerEngineUnavailable

CASES_FILE = Path(__file__).resolve().parents[1] / "evals" / "cases.json"


def _answered(answer="Sara has 3 open cases.", refs=("cases:1",)):
    citations = []
    items = []
    for ref in refs:
        table, record_id = ref.split(":")
        citations.append(RecordCitation(table=table, id=int(record_id), fields=[]))
        items.append(Record(table=table, id=int(record_id), fields={}))
    return AnswerResponse(status="answered", answer=answer, items=items, citations=citations)


class FakeEngine:
    def __init__(self, responses):
        self.responses = responses
        self.calls = []

    def answer(self, question, thread_id):
        self.calls.append((question, thread_id))
        response = self.responses[question]
        if isinstance(response, Exception):
            raise response
        return response


def test_score_passes_when_status_refs_and_text_match():
    case = EvalCase(question="q", expected_status="answered", must_cite=["cases:1"], answer_contains=["3"])
    result = score(case, _answered())
    assert result.passed
    assert result.problems == []


def test_score_fails_on_wrong_status():
    case = EvalCase(question="q", expected_status="refused")
    result = score(case, _answered())
    assert not result.passed
    assert result.problems == ["expected status refused, got answered"]


def test_score_lists_missing_citations():
    case = EvalCase(question="q", expected_status="answered", must_cite=["cases:1", "cases:8"])
    result = score(case, _answered())
    assert not result.passed
    assert result.problems == ["missing citation(s) cases:8"]


def test_score_accepts_clarification_options_as_cited_refs():
    response = AnswerResponse(
        status="needs_clarification",
        answer="Which Maria?",
        clarification=Clarification(
            question="Which Maria?",
            options=[
                ClarificationOption(label="Maria Lopez", table="clients", id=3),
                ClarificationOption(label="Maria Santos", table="clients", id=7),
            ],
        ),
    )
    case = EvalCase(question="q", expected_status="needs_clarification", must_cite=["clients:3", "clients:7"])
    assert score(case, response).passed


def test_score_checks_answer_text_case_insensitively():
    case = EvalCase(question="q", expected_status="answered", answer_contains=["SARA", "30 days"])
    result = score(case, _answered())
    assert not result.passed
    assert result.problems == ["answer does not mention '30 days'"]


def test_query_citations_do_not_count_as_record_refs():
    response = AnswerResponse(status="answered", answer="3", citations=[QueryCitation(trace_step=1)])
    case = EvalCase(question="q", expected_status="answered", must_cite=["cases:1"])
    assert not score(case, response).passed


def test_run_cases_uses_a_fresh_thread_per_case_and_reports_engine_errors():
    cases = [
        EvalCase(question="ok", expected_status="answered"),
        EvalCase(question="boom", expected_status="answered"),
    ]
    engine = FakeEngine({"ok": _answered(), "boom": AnswerEngineUnavailable("down")})

    results = run_cases(engine, cases)

    assert [r.passed for r in results] == [True, False]
    assert results[1].actual_status == "error"
    assert results[1].problems == ["engine error: down"]
    thread_ids = [thread_id for _, thread_id in engine.calls]
    assert len(set(thread_ids)) == 2


def test_main_exits_2_without_an_api_key(capsys):
    settings = Settings(LLM_API_KEY="")
    assert main([], settings=settings) == 2
    assert "set LLM_API_KEY" in capsys.readouterr().err


def test_load_cases_rejects_unknown_keys(tmp_path):
    path = tmp_path / "cases.json"
    path.write_text(json.dumps([{"question": "q", "expected_status": "answered", "typo": 1}]))
    with pytest.raises(ValueError):
        load_cases(path)


def test_shipped_cases_cover_every_required_behaviour():
    cases = load_cases(CASES_FILE)
    statuses = Counter(case.expected_status for case in cases)
    assert statuses["answered"] >= 8
    assert statuses["needs_clarification"] >= 2
    assert statuses["general"] >= 2
    assert statuses["refused"] >= 4
    assert any("ignore" in case.question.lower() for case in cases)


def test_a_verifier_rejection_does_not_count_as_a_deliberate_refusal():
    response = AnswerResponse(
        status="refused",
        answer="I couldn't verify an answer against the records, so I won't guess.",
        refusal_reason="verification_failed",
        verification_errors=["cited record cases:99 was not returned by any tool"],
    )
    result = score(EvalCase(question="q", expected_status="refused"), response)
    assert not result.passed
    assert result.problems == ["verifier: cited record cases:99 was not returned by any tool"]


def test_render_shows_the_tool_path_of_a_failing_case():
    response = AnswerResponse(
        status="refused",
        answer="x",
        refusal_reason="step_limit",
        verification_errors=["no answer after 6 model calls"],
        trace=[
            TraceStep(step=0, tool="search_notes", args={"keywords": ["bus"]}, returned_ids=[]),
            TraceStep(step=1, tool="lookup_entities", args={"kind": "client", "name": "Aisha"}, returned_ids=[]),
        ],
    )
    result = score(EvalCase(question="q", expected_status="answered"), response)
    assert result.tools == ["search_notes", "lookup_entities"]
    assert "tools: search_notes -> lookup_entities" in render([result])


def test_answer_contains_entry_can_list_alternatives():
    case = EvalCase(question="q", expected_status="answered", answer_contains=[["30 days", "since 2026-10-31"]])
    assert score(case, _answered(answer="Stale since 2026-10-31.")).passed
    result = score(case, _answered(answer="Stale lately."))
    assert result.problems == ["answer does not mention any of '30 days', 'since 2026-10-31'"]
