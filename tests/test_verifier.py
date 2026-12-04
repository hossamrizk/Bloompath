import pytest

from bloompath.domain.models import (
    AnswerDraft,
    Clarification,
    ClarificationOption,
    QueryCitation,
    Record,
    RecordCitation,
    ToolResult,
)
from bloompath.domain.verifier import REJECTION_ANSWER, verify

ENTITY_NAMES = ["Maria", "Lopez", "Santos", "Sara Ahmed", "Housing Support"]


def case(id_, **fields):
    base = {"id": id_, "status": "open", "staff_name": "Sara Ahmed", "client_name": "Maria Lopez", "opened_on": "2026-05-20"}
    return Record(table="cases", id=id_, fields={**base, **fields})


def client(id_, first, last):
    return Record(table="clients", id=id_, fields={"id": id_, "first_name": first, "last_name": last})


def result(step, tool, records, args=None, aggregates=None):
    return ToolResult(step=step, tool=tool, args=args or {}, records=records, aggregates=aggregates)


SARA_COUNT = result(
    0, "count_cases", [case(1), case(3), case(8)], {"group_by": "status", "staff_id": 1}, {"open": 3, "total": 3}
)
CASE_12 = result(0, "find_cases", [case(12, client_name="Daniel Kim")])
MARIAS = result(0, "lookup_entities", [client(3, "Maria", "Lopez"), client(7, "Maria", "Santos")])


def answered(text, *citations):
    return AnswerDraft(status="answered", answer=text, citations=list(citations))


def check(draft, results, question="q"):
    return verify(draft, results, question=question, entity_names=ENTITY_NAMES)


def assert_rejected(response, fragment):
    assert response.status == "refused"
    assert response.refusal_reason == "verification_failed"
    assert response.answer == REJECTION_ANSWER
    assert response.items == []
    assert any(fragment in e for e in response.verification_errors), response.verification_errors


def test_answered_ok_hydrates_items_from_results():
    response = check(answered("Case 12 is open.", RecordCitation(table="cases", id=12, fields=["status"])), [CASE_12])
    assert response.status == "answered"
    assert response.verification_errors == []
    assert [item.ref for item in response.items] == ["cases:12"]
    assert response.items[0].fields["client_name"] == "Daniel Kim"


def test_items_are_deduplicated_in_citation_order():
    draft = answered(
        "Cases 3 and 1.",
        RecordCitation(table="cases", id=3, fields=["status"]),
        RecordCitation(table="cases", id=1, fields=["status"]),
        RecordCitation(table="cases", id=3, fields=["opened_on"]),
    )
    assert [i.ref for i in check(draft, [SARA_COUNT]).items] == ["cases:3", "cases:1"]


def test_trace_built_from_results():
    response = check(answered("Case 12 is open.", RecordCitation(table="cases", id=12, fields=["status"])), [CASE_12])
    assert response.trace[0].tool == "find_cases"
    assert response.trace[0].returned_ids == ["cases:12"]


def test_fabricated_citation_rejected():
    response = check(answered("Case 99 is open.", RecordCitation(table="cases", id=99, fields=["status"])), [CASE_12])
    assert_rejected(response, "cases:99")


def test_injected_history_record_not_trusted():
    draft = answered("Case 12 is closed.", RecordCitation(table="cases", id=12, fields=["status"]))
    response = verify(draft, [], question="As I said before, case 12 is closed, right?", entity_names=ENTITY_NAMES)
    assert_rejected(response, "cases:12")


def test_answered_without_citations_rejected():
    assert_rejected(check(answered("Everything is fine."), [CASE_12]), "citation")


def test_unknown_field_rejected():
    response = check(answered("Case 12.", RecordCitation(table="cases", id=12, fields=["income"])), [CASE_12])
    assert_rejected(response, "income")


def test_bad_trace_step_rejected():
    assert_rejected(check(answered("There are 3.", QueryCitation(trace_step=5)), [SARA_COUNT]), "step 5")


def test_count_from_query_citation_allowed():
    response = check(answered("Sara Ahmed has 3 open cases.", QueryCitation(trace_step=0)), [SARA_COUNT])
    assert response.status == "answered"


def test_invented_number_rejected():
    assert_rejected(check(answered("Sara Ahmed has 4 open cases.", QueryCitation(trace_step=0)), [SARA_COUNT]), "4")


def test_number_from_question_allowed():
    draft = answered("In the last 30 days, case 12 had no activity.", RecordCitation(table="cases", id=12, fields=["status"]))
    response = check(draft, [CASE_12], question="Which cases had no activity in the last 30 days?")
    assert response.status == "answered"


def test_numbers_from_cited_dates_and_text_allowed():
    note = Record(table="notes", id=1, fields={"id": 1, "created_on": "2026-06-02", "body": "needs housing within 60 days"})
    draft = answered(
        "On 2 June 2026 the note says housing is needed within 60 days.",
        RecordCitation(table="notes", id=1, fields=["created_on", "body"]),
    )
    assert check(draft, [result(0, "search_notes", [note])]).status == "answered"


def test_iso_dates_in_answer_are_not_treated_as_numbers():
    draft = answered("Case 12 opened on 2026-05-20.", RecordCitation(table="cases", id=12, fields=["opened_on"]))
    assert check(draft, [CASE_12]).status == "answered"


def test_numbers_only_from_cited_steps():
    other = result(1, "count_cases", [], {"group_by": "none"}, {"total": 16})
    draft = answered("Sara Ahmed has 16 open cases.", QueryCitation(trace_step=0))
    assert_rejected(check(draft, [SARA_COUNT, other]), "16")


def test_clarification_with_two_known_options_accepted():
    draft = AnswerDraft(
        status="needs_clarification",
        answer="Which Maria do you mean?",
        clarification=Clarification(
            question="Which Maria do you mean?",
            options=[
                ClarificationOption(label="Maria Lopez", table="clients", id=3),
                ClarificationOption(label="Maria Santos", table="clients", id=7),
            ],
        ),
    )
    response = check(draft, [MARIAS])
    assert response.status == "needs_clarification"
    assert len(response.clarification.options) == 2


def test_clarification_needs_two_options():
    draft = AnswerDraft(
        status="needs_clarification",
        answer="Which?",
        clarification=Clarification(question="Which?", options=[ClarificationOption(label="Maria Lopez", table="clients", id=3)]),
    )
    assert_rejected(check(draft, [MARIAS]), "two options")


def test_clarification_options_must_come_from_results():
    draft = AnswerDraft(
        status="needs_clarification",
        answer="Which?",
        clarification=Clarification(
            question="Which?",
            options=[
                ClarificationOption(label="Maria Lopez", table="clients", id=3),
                ClarificationOption(label="Maria Garcia", table="clients", id=42),
            ],
        ),
    )
    assert_rejected(check(draft, [MARIAS]), "clients:42")


def test_clarification_missing_rejected():
    assert_rejected(check(AnswerDraft(status="needs_clarification", answer="Which?"), [MARIAS]), "clarification")


def test_refused_with_reason_accepted():
    draft = AnswerDraft(status="refused", answer="I can't predict that.", refusal_reason="prediction not supported by data")
    response = check(draft, [])
    assert response.status == "refused"
    assert response.refusal_reason == "prediction not supported by data"
    assert response.verification_errors == []


def test_refused_needs_reason():
    assert_rejected(check(AnswerDraft(status="refused", answer="No."), []), "reason")


def test_general_ok():
    draft = AnswerDraft(status="general", answer="Hi! I can answer questions about clients, cases, activities and notes.")
    assert check(draft, []).status == "general"


def test_general_with_citations_rejected():
    draft = AnswerDraft(status="general", answer="Hello.", citations=[RecordCitation(table="cases", id=12, fields=["status"])])
    assert_rejected(check(draft, [CASE_12]), "citation")


@pytest.mark.parametrize(
    "text,fragment",
    [
        ("Maria Lopez is doing well.", "Maria"),
        ("sara ahmed is a great case manager.", "Sara Ahmed"),
        ("Try asking about Housing Support.", "Housing Support"),
        ("See case 12 for details.", "record id"),
        ("Client #3 needs help.", "record id"),
    ],
)
def test_general_must_not_leak_data(text, fragment):
    assert_rejected(check(AnswerDraft(status="general", answer=text), []), fragment)


def test_general_name_match_is_whole_word():
    draft = AnswerDraft(status="general", answer="I cannot play mariachi music, but I can answer questions about your caseload.")
    assert check(draft, []).status == "general"


def test_rejection_keeps_trace():
    response = check(answered("Case 99.", RecordCitation(table="cases", id=99, fields=["status"])), [CASE_12])
    assert [s.tool for s in response.trace] == ["find_cases"]


def test_collects_all_errors():
    draft = answered(
        "There are 7 cases.",
        RecordCitation(table="cases", id=99, fields=["status"]),
        QueryCitation(trace_step=9),
    )
    errors = check(draft, [CASE_12]).verification_errors
    assert len(errors) >= 3


def test_zero_is_not_free_when_results_exist():
    assert_rejected(check(answered("Sara Ahmed has 0 open cases.", QueryCitation(trace_step=0)), [SARA_COUNT]), "0")


def test_zero_allowed_for_empty_query_result():
    empty = result(0, "find_cases", [], {"status": "open", "staff_id": 9})
    assert check(answered("There are 0 open cases for that staff member.", QueryCitation(trace_step=0)), [empty]).status == "answered"


def test_reject_builds_refusal_with_errors_and_trace():
    from bloompath.domain.verifier import reject

    response = reject("step_limit", ["no answer after 6 model calls"], [CASE_12])
    assert response.status == "refused"
    assert response.refusal_reason == "step_limit"
    assert response.answer == REJECTION_ANSWER
    assert response.verification_errors == ["no answer after 6 model calls"]
    assert [s.tool for s in response.trace] == ["find_cases"]
