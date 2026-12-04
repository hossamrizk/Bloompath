import re
from collections.abc import Iterable

from bloompath.domain.models import (
    AnswerDraft,
    AnswerResponse,
    Record,
    RecordCitation,
    ToolResult,
    TraceStep,
)

REJECTION_ANSWER = "I couldn't verify an answer against the records, so I won't guess."

_ISO_DATE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")
_INTEGER = re.compile(r"\d+")
_RECORD_ID_MENTION = re.compile(r"\b(case|client|note|staff)\s*#?\s*\d+\b", re.IGNORECASE)


def verify(
    draft: AnswerDraft,
    results: list[ToolResult],
    *,
    question: str,
    entity_names: Iterable[str],
) -> AnswerResponse:
    """Check a model's draft against what the tools actually returned in this request.

    Facts in the response come from `results`, never from the draft: cited records
    are re-read from the tool output, and any rule violation turns the whole answer
    into a refusal that lists every problem found.
    """
    records_by_ref = {record.ref: record for result in results for record in result.records}
    results_by_step = {result.step: result for result in results}
    trace = [_trace_step(result) for result in results]

    if draft.status == "answered":
        errors = _check_answered(draft, records_by_ref, results_by_step, question)
    elif draft.status == "needs_clarification":
        errors = _check_clarification(draft, records_by_ref)
    elif draft.status == "refused":
        errors = [] if (draft.refusal_reason or "").strip() else ["a refusal must give a reason"]
    else:
        errors = _check_general(draft, entity_names)

    if errors:
        return reject("verification_failed", errors, results)

    return AnswerResponse(
        status=draft.status,
        answer=draft.answer,
        items=_hydrate(draft, records_by_ref),
        citations=draft.citations,
        clarification=draft.clarification,
        refusal_reason=draft.refusal_reason,
        trace=trace,
    )


def reject(reason: str, errors: list[str], results: list[ToolResult]) -> AnswerResponse:
    """A refusal that explains why no answer is given, keeping the trace of what was tried."""
    return AnswerResponse(
        status="refused",
        answer=REJECTION_ANSWER,
        refusal_reason=reason,
        verification_errors=errors,
        trace=[_trace_step(result) for result in results],
    )


def _trace_step(result: ToolResult) -> TraceStep:
    return TraceStep(
        step=result.step,
        tool=result.tool,
        args=result.args,
        returned_ids=[record.ref for record in result.records],
        truncated=result.truncated,
    )


def _check_answered(
    draft: AnswerDraft,
    records_by_ref: dict[str, Record],
    results_by_step: dict[int, ToolResult],
    question: str,
) -> list[str]:
    if not draft.citations:
        return ["an answer must have at least one citation"]

    errors: list[str] = []
    cited_records: list[Record] = []
    cited_steps: list[ToolResult] = []

    for citation in draft.citations:
        if isinstance(citation, RecordCitation):
            record = records_by_ref.get(citation.ref)
            if record is None:
                errors.append(f"cited record {citation.ref} was not returned by any tool")
                continue
            unknown = [field for field in citation.fields if field not in record.fields]
            if unknown:
                errors.append(f"cited record {citation.ref} has no field(s) {', '.join(unknown)}")
            cited_records.append(record)
        else:
            step = results_by_step.get(citation.trace_step)
            if step is None:
                errors.append(f"cited trace step {citation.trace_step} does not exist")
                continue
            cited_steps.append(step)

    allowed = _allowed_numbers(question, cited_records, cited_steps)
    unsupported = sorted({n for n in _numbers_in(draft.answer) if n not in allowed})
    if unsupported:
        errors.append(
            f"answer states number(s) {', '.join(map(str, unsupported))} not found in the cited results"
        )
    return errors


def _check_clarification(draft: AnswerDraft, records_by_ref: dict[str, Record]) -> list[str]:
    if draft.clarification is None:
        return ["a clarification request must include the clarification and its options"]
    options = draft.clarification.options
    errors = []
    if len(options) < 2:
        errors.append("a clarification must offer at least two options")
    errors += [
        f"clarification option {option.ref} was not returned by any tool"
        for option in options
        if option.ref not in records_by_ref
    ]
    return errors


def _check_general(draft: AnswerDraft, entity_names: Iterable[str]) -> list[str]:
    errors = []
    if draft.citations:
        errors.append("a general reply must not have citations")
    for name in entity_names:
        if re.search(rf"\b{re.escape(name)}\b", draft.answer, re.IGNORECASE):
            errors.append(f"a general reply must not mention '{name}'")
    if _RECORD_ID_MENTION.search(draft.answer):
        errors.append("a general reply must not mention a record id")
    return errors


def _numbers_in(text: str) -> set[int]:
    return {int(n) for n in _INTEGER.findall(_ISO_DATE.sub(" ", text))}


def _numbers_in_value(value: object) -> set[int]:
    if isinstance(value, bool) or value is None:
        return set()
    if isinstance(value, int):
        return {value}
    if isinstance(value, str):
        return {int(n) for n in _INTEGER.findall(value)}
    if isinstance(value, list | tuple):
        return set().union(*(_numbers_in_value(v) for v in value)) if value else set()
    return set()


def _record_numbers(record: Record) -> set[int]:
    return {record.id}.union(*(_numbers_in_value(v) for v in record.fields.values()))


def _allowed_numbers(question: str, cited_records: list[Record], cited_steps: list[ToolResult]) -> set[int]:
    allowed = {int(n) for n in _INTEGER.findall(question)}
    if cited_records:
        allowed.add(len({record.ref for record in cited_records}))
    for record in cited_records:
        allowed |= _record_numbers(record)
    for step in cited_steps:
        allowed.add(len(step.records))
        allowed |= set((step.aggregates or {}).values())
        for value in step.args.values():
            allowed |= _numbers_in_value(value)
        for record in step.records:
            allowed |= _record_numbers(record)
    return allowed


def _hydrate(draft: AnswerDraft, records_by_ref: dict[str, Record]) -> list[Record]:
    items: dict[str, Record] = {}
    for citation in draft.citations:
        if isinstance(citation, RecordCitation) and citation.ref not in items:
            items[citation.ref] = records_by_ref[citation.ref]
    return list(items.values())
