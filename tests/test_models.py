import json

from bloompath.domain.models import AnswerDraft, QueryCitation, RecordCitation


def test_citation_kind_is_inferred_when_missing():
    draft = AnswerDraft.model_validate(
        {
            "status": "answered",
            "answer": "x",
            "citations": [{"trace_step": 0}, {"table": "cases", "id": 3, "fields": ["status"]}],
        }
    )
    assert isinstance(draft.citations[0], QueryCitation)
    assert isinstance(draft.citations[1], RecordCitation)


def test_explicit_citation_kind_still_works():
    draft = AnswerDraft.model_validate(
        {"status": "answered", "answer": "x", "citations": [{"kind": "query", "trace_step": 2}]}
    )
    assert draft.citations[0].trace_step == 2


def test_answer_draft_schema_has_no_dangling_refs():
    schema = json.dumps(AnswerDraft.model_json_schema())
    assert '"discriminator"' not in schema


def test_answer_draft_fields_are_described_for_the_model():
    properties = AnswerDraft.model_json_schema()["properties"]
    for field in ("status", "answer", "citations", "clarification", "refusal_reason"):
        assert properties[field].get("description"), field
    assert "needs_clarification" in properties["clarification"]["description"]
