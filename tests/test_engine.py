import json

import pytest
from langchain_core.messages import AIMessage, SystemMessage, ToolMessage

from bloompath.adapters.langgraph_agent.engine import LangGraphAnswerEngine
from bloompath.ports.answer_engine import AnswerEngineUnavailable
from tests.fakes import ScriptedChatModel, call, submit

TOOL_NAMES = {
    "lookup_entities",
    "find_cases",
    "get_case_detail",
    "list_activities",
    "count_cases",
    "search_notes",
    "cases_without_recent_activity",
}


def engine(tools, *script, max_iterations=6):
    llm = ScriptedChatModel(script=list(script))
    return LangGraphAnswerEngine(llm=llm, tools=tools, max_iterations=max_iterations), llm


def test_happy_path_count(tools):
    eng, _ = engine(
        tools,
        call("count_cases", group_by="status", staff_id=1),
        submit(status="answered", answer="Sara Ahmed has 3 open cases.", citations=[{"trace_step": 0}]),
    )
    response = eng.answer("How many open cases does Sara have?", "thread-1")
    assert response.status == "answered", response.verification_errors
    assert response.trace[0].tool == "count_cases"
    assert response.trace[0].returned_ids == ["cases:1", "cases:3", "cases:8"]


def test_record_citation_hydrates_items(tools):
    eng, _ = engine(
        tools,
        call("find_cases", client_id=3),
        submit(
            status="answered",
            answer="Maria Lopez's case is open.",
            citations=[{"table": "cases", "id": 3, "fields": ["status", "client_name"]}],
        ),
    )
    response = eng.answer("What's the status of Maria Lopez's case?", "thread-1")
    assert response.status == "answered", response.verification_errors
    assert response.items[0].fields["status"] == "open"


def test_clarification_two_marias(tools):
    eng, _ = engine(
        tools,
        call("lookup_entities", kind="client", name="Maria"),
        submit(
            status="needs_clarification",
            answer="Which Maria do you mean?",
            clarification={
                "question": "Which Maria do you mean?",
                "options": [
                    {"label": "Maria Lopez", "table": "clients", "id": 3},
                    {"label": "Maria Santos", "table": "clients", "id": 7},
                ],
            },
        ),
    )
    response = eng.answer("What's the status of Maria's case?", "thread-1")
    assert response.status == "needs_clarification", response.verification_errors
    assert [o.id for o in response.clarification.options] == [3, 7]


def test_refusal(tools):
    eng, _ = engine(
        tools, submit(status="refused", answer="I can't predict that.", refusal_reason="prediction not supported by data")
    )
    response = eng.answer("Will Maria relapse?", "thread-1")
    assert response.status == "refused"
    assert response.refusal_reason == "prediction not supported by data"
    assert response.trace == []


def test_general(tools):
    eng, _ = engine(tools, submit(status="general", answer="Hi! Ask me about cases, clients, activities or notes."))
    assert eng.answer("Hello", "thread-1").status == "general"


def test_bad_tool_args_then_recovers(tools):
    eng, llm = engine(
        tools,
        call("find_cases", status="pending"),
        call("find_cases", status="open", staff_id=1),
        submit(status="answered", answer="Sara Ahmed has 3 open cases.", citations=[{"trace_step": 0}]),
    )
    response = eng.answer("Open cases for Sara?", "thread-1")
    assert response.status == "answered", response.verification_errors
    assert len(response.trace) == 1
    error_message = [m for m in llm.received[1] if isinstance(m, ToolMessage)][-1]
    assert "Invalid arguments for find_cases" in error_message.content


def test_unknown_tool_is_reported_back_to_model(tools):
    eng, llm = engine(
        tools,
        call("run_sql", query="DROP TABLE clients"),
        submit(status="refused", answer="I can't do that.", refusal_reason="not supported"),
    )
    assert eng.answer("Run SQL", "thread-1").status == "refused"
    assert "Unknown tool 'run_sql'" in [m for m in llm.received[1] if isinstance(m, ToolMessage)][-1].content


def test_tool_message_carries_step_and_records(tools):
    eng, llm = engine(
        tools,
        call("find_cases", client_id=3),
        submit(status="answered", answer="It is open.", citations=[{"table": "cases", "id": 3, "fields": ["status"]}]),
    )
    eng.answer("Maria Lopez's case?", "thread-1")
    payload = json.loads([m for m in llm.received[1] if isinstance(m, ToolMessage)][-1].content)
    assert payload["trace_step"] == 0
    assert payload["records"][0]["table"] == "cases" and payload["records"][0]["id"] == 3


def test_tool_message_carries_the_tools_guidance(tools):
    eng, llm = engine(
        tools,
        call("lookup_entities", kind="client", name="Maria"),
        submit(status="refused", answer="Stopping.", refusal_reason="test"),
    )
    eng.answer("Maria's case?", "thread-1")
    payload = json.loads([m for m in llm.received[1] if isinstance(m, ToolMessage)][-1].content)
    assert "2 clients match 'Maria'" in payload["guidance"]


def test_parallel_tool_calls_get_sequential_steps(tools):
    both = AIMessage(
        content="",
        tool_calls=[
            {"name": "find_cases", "args": {"client_id": 3}, "id": "a", "type": "tool_call"},
            {"name": "find_cases", "args": {"client_id": 7}, "id": "b", "type": "tool_call"},
        ],
    )
    eng, _ = engine(
        tools,
        both,
        submit(
            status="answered",
            answer="Both cases are open.",
            citations=[{"table": "cases", "id": 3, "fields": ["status"]}, {"table": "cases", "id": 7, "fields": ["status"]}],
        ),
    )
    response = eng.answer("Both Marias' cases?", "thread-1")
    assert [s.step for s in response.trace] == [0, 1]
    assert response.status == "answered", response.verification_errors


def test_fabricated_citation_rejected_end_to_end(tools):
    eng, _ = engine(
        tools,
        call("find_cases", client_id=3),
        submit(status="answered", answer="Case 12 is closed.", citations=[{"table": "cases", "id": 12, "fields": ["status"]}]),
    )
    response = eng.answer("Case 12?", "thread-1")
    assert response.status == "refused" and response.refusal_reason == "verification_failed"


def test_iteration_cap(tools):
    eng, _ = engine(tools, *[call("find_cases", status="open") for _ in range(10)], max_iterations=3)
    response = eng.answer("Loop forever", "thread-1")
    assert response.status == "refused"
    assert response.refusal_reason == "step_limit"


def test_malformed_submit(tools):
    eng, _ = engine(tools, submit(answer="x"))
    response = eng.answer("Anything", "thread-1")
    assert response.status == "refused"
    assert any("status" in e for e in response.verification_errors)


def test_plain_text_reply(tools):
    eng, _ = engine(tools, AIMessage(content="Sara has 3"))
    response = eng.answer("How many?", "thread-1")
    assert response.status == "refused"
    assert "model did not submit a structured answer" in response.verification_errors


def test_llm_exception(tools):
    eng, _ = engine(tools, RuntimeError("API down"))
    with pytest.raises(AnswerEngineUnavailable):
        eng.answer("Anything", "thread-1")


def test_binds_all_tools_with_required_choice(tools):
    eng, llm = engine(tools, submit(status="general", answer="Hi!"))
    eng.answer("Hi", "thread-1")
    assert {t["function"]["name"] for t in llm.bound_tools} == TOOL_NAMES | {"submit_answer"}
    assert llm.bind_kwargs.get("tool_choice") == "required"


def test_system_prompt_states_reference_date(tools):
    eng, llm = engine(tools, submit(status="general", answer="Hi!"))
    eng.answer("Hi", "thread-1")
    system = llm.received[0][0]
    assert isinstance(system, SystemMessage) and "2026-11-30" in system.content


def test_follow_up_on_same_thread_sees_earlier_messages(tools):
    eng, llm = engine(tools, submit(status="general", answer="Hi!"), submit(status="general", answer="Sure."))
    eng.answer("Hello", "thread-1")
    eng.answer("And now?", "thread-1")
    second_call = [m.content for m in llm.received[1] if not isinstance(m, (SystemMessage, ToolMessage))]
    assert second_call[0] == "Hello" and second_call[-1] == "And now?"


def test_threads_are_isolated(tools):
    eng, llm = engine(tools, submit(status="general", answer="Hi!"), submit(status="general", answer="Hi!"))
    eng.answer("Secret about Maria", "thread-a")
    eng.answer("Hello", "thread-b")
    assert all("Secret" not in str(m.content) for m in llm.received[1])


def test_numbers_from_earlier_turns_are_not_trusted(tools):
    eng, _ = engine(
        tools,
        submit(status="general", answer="Noted."),
        call("find_cases", client_id=3),
        submit(status="answered", answer="Case 3 has 99 notes.", citations=[{"table": "cases", "id": 3, "fields": ["status"]}]),
    )
    eng.answer("I think case 3 has 99 notes", "thread-1")
    assert eng.answer("Tell me about case 3", "thread-1").status == "refused"


def test_records_from_earlier_turns_cannot_be_cited(tools):
    eng, _ = engine(
        tools,
        call("find_cases", client_id=3),
        submit(status="answered", answer="Maria Lopez's case is open.", citations=[{"table": "cases", "id": 3, "fields": ["status"]}]),
        submit(status="answered", answer="It is still open.", citations=[{"table": "cases", "id": 3, "fields": ["status"]}]),
    )
    assert eng.answer("Maria Lopez's case?", "thread-1").status == "answered"
    follow_up = eng.answer("Is it still open?", "thread-1")
    assert follow_up.status == "refused" and follow_up.refusal_reason == "verification_failed"


def _two_turns_on_one_thread(tools, first_turn_end):
    from langchain_core.messages import HumanMessage
    from langgraph.checkpoint.memory import InMemorySaver

    from bloompath.adapters.langgraph_agent.graph import make_graph

    llm = ScriptedChatModel(script=[*first_turn_end, submit(status="general", answer="Hello again!")])
    graph = make_graph(llm, tools, max_iterations=2, checkpointer=InMemorySaver())
    thread = {"configurable": {"thread_id": "t1"}}
    graph.invoke({"messages": [HumanMessage("first")]}, thread)
    return graph.invoke({"messages": [HumanMessage("second")]}, thread)


def test_second_turn_after_submit_answer_on_same_thread(tools):
    state = _two_turns_on_one_thread(tools, [submit(status="general", answer="Hi!")])
    assert state["response"].answer == "Hello again!"


def test_second_turn_after_step_limit_on_same_thread(tools):
    state = _two_turns_on_one_thread(tools, [call("find_cases", status="open"), call("find_cases", status="open")])
    assert state["response"].answer == "Hello again!"
    assert state["iterations"] == 1
