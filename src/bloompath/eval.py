"""Live evaluation against the real model.

Runs each labelled question in `evals/cases.json` on a fresh thread and checks the
status, the record refs the answer must cite, and words the answer must contain.
Costs real API credit, so it is opt-in and never part of the unit tests.

Run: python -m bloompath.eval [--cases evals/cases.json]
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import uuid
from pathlib import Path

from pydantic import BaseModel, ConfigDict, TypeAdapter

from bloompath.domain.models import AnswerResponse, RecordCitation, Status
from bloompath.infra.config import Settings, get_settings
from bloompath.ports.answer_engine import AnswerEngine, AnswerEngineUnavailable

DEFAULT_CASES = Path("evals/cases.json")


class EvalCase(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    question: str
    expected_status: Status
    must_cite: list[str] = []
    answer_contains: list[str | list[str]] = []


class CaseResult(BaseModel):
    question: str
    expected_status: Status
    actual_status: str
    problems: list[str]
    tools: list[str] = []
    latency_ms: int = 0

    @property
    def passed(self) -> bool:
        return not self.problems


def load_cases(path: Path) -> list[EvalCase]:
    return TypeAdapter(list[EvalCase]).validate_json(Path(path).read_text())


def _cited_refs(response: AnswerResponse) -> set[str]:
    refs = {citation.ref for citation in response.citations if isinstance(citation, RecordCitation)}
    refs |= {item.ref for item in response.items}
    if response.clarification is not None:
        refs |= {option.ref for option in response.clarification.options}
    return refs


def _missing_text(expected: str | list[str], answer: str) -> str | None:
    alternatives = [expected] if isinstance(expected, str) else expected
    if any(text.lower() in answer.lower() for text in alternatives):
        return None
    if len(alternatives) == 1:
        return f"answer does not mention '{alternatives[0]}'"
    return f"answer does not mention any of {', '.join(repr(text) for text in alternatives)}"


def score(case: EvalCase, response: AnswerResponse, latency_ms: int = 0) -> CaseResult:
    """Compare one response with its labelled expectation."""
    problems = []
    if response.status != case.expected_status:
        problems.append(f"expected status {case.expected_status}, got {response.status}")
    missing = [ref for ref in case.must_cite if ref not in _cited_refs(response)]
    if missing:
        problems.append(f"missing citation(s) {', '.join(missing)}")
    missing_text = (_missing_text(expected, response.answer) for expected in case.answer_contains)
    problems += [problem for problem in missing_text if problem]
    problems += [f"verifier: {error}" for error in response.verification_errors]
    return CaseResult(
        question=case.question,
        expected_status=case.expected_status,
        actual_status=response.status,
        problems=problems,
        tools=[step.tool for step in response.trace],
        latency_ms=latency_ms,
    )


def run_cases(engine: AnswerEngine, cases: list[EvalCase]) -> list[CaseResult]:
    results = []
    for case in cases:
        started = time.perf_counter()
        try:
            response = engine.answer(case.question, thread_id=f"eval-{uuid.uuid4().hex}")
        except AnswerEngineUnavailable as error:
            results.append(
                CaseResult(
                    question=case.question,
                    expected_status=case.expected_status,
                    actual_status="error",
                    problems=[f"engine error: {error}"],
                )
            )
            continue
        latency_ms = round((time.perf_counter() - started) * 1000)
        results.append(score(case, response, latency_ms))
    return results


def render(results: list[CaseResult]) -> str:
    lines = []
    for result in results:
        mark = "PASS" if result.passed else "FAIL"
        lines.append(
            f"{mark}  {result.expected_status:<19} {result.actual_status:<19} "
            f"{result.latency_ms:>6} ms  {result.question}"
        )
        lines += [f"        - {problem}" for problem in result.problems]
        if not result.passed and result.tools:
            lines.append(f"        tools: {' -> '.join(result.tools)}")
    passed = sum(result.passed for result in results)
    lines.append(f"\n{passed}/{len(results)} passed")
    return "\n".join(lines)


def main(argv: list[str] | None = None, *, settings: Settings | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run the live evaluation against the real model.")
    parser.add_argument("--cases", type=Path, default=DEFAULT_CASES)
    parser.add_argument("--json", type=Path, help="Also write the results to this file")
    args = parser.parse_args(argv)

    settings = settings or get_settings()
    if settings.llm_api_key is None:
        print("set LLM_API_KEY to run the live eval", file=sys.stderr)
        return 2

    from bloompath.composition import build_engine, ensure_database

    ensure_database(settings)
    engine = build_engine(settings)
    results = run_cases(engine, load_cases(args.cases))
    print(render(results))
    if args.json:
        args.json.write_text(json.dumps([r.model_dump() | {"passed": r.passed} for r in results], indent=2))
    return 0 if all(result.passed for result in results) else 1


if __name__ == "__main__":
    sys.exit(main())
