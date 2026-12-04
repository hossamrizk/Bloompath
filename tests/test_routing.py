from langchain_core.messages import AIMessage, HumanMessage

from bloompath.adapters.langgraph_agent.routing import GIVE_UP, TOOLS, VERIFY, Router
from tests.fakes import call, submit


def route(*messages, iterations=1, max_iterations=6):
    return Router(max_iterations)({"messages": list(messages), "iterations": iterations})


def test_data_tool_call_goes_to_tools():
    assert route(HumanMessage("q"), call("find_cases")) == TOOLS


def test_submit_answer_goes_to_verify():
    assert route(HumanMessage("q"), submit(status="general", answer="Hi")) == VERIFY


def test_submit_alongside_other_calls_goes_to_verify():
    both = AIMessage(
        content="",
        tool_calls=[
            {"name": "find_cases", "args": {}, "id": "a", "type": "tool_call"},
            {"name": "submit_answer", "args": {}, "id": "b", "type": "tool_call"},
        ],
    )
    assert route(HumanMessage("q"), both) == VERIFY


def test_plain_text_goes_to_verify():
    assert route(HumanMessage("q"), AIMessage(content="hello")) == VERIFY


def test_step_limit_goes_to_give_up():
    assert route(HumanMessage("q"), call("find_cases"), iterations=6, max_iterations=6) == GIVE_UP
