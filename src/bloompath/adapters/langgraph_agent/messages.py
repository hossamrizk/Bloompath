from langchain_core.messages import AIMessage, AnyMessage, HumanMessage, ToolMessage


def pending_tool_calls(messages: list[AnyMessage]) -> list[dict]:
    last = messages[-1] if messages else None
    return list(last.tool_calls) if isinstance(last, AIMessage) else []


def close_pending_tool_calls(messages: list[AnyMessage], content: str) -> list[ToolMessage]:
    """Answer the last assistant message's tool calls so the thread stays valid for the next turn."""
    return [ToolMessage(content=content, tool_call_id=call["id"]) for call in pending_tool_calls(messages)]


def latest_question(messages: list[AnyMessage]) -> str:
    return next((str(m.content) for m in reversed(messages) if isinstance(m, HumanMessage)), "")
