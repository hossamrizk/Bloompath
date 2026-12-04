import json

from langchain_core.messages import ToolMessage

from bloompath.adapters.langgraph_agent.messages import pending_tool_calls
from bloompath.adapters.langgraph_agent.state import AgentState
from bloompath.application.tools import ToolArgsError, ToolService, UnknownToolError
from bloompath.domain.models import ToolResult


def _tool_message(result: ToolResult, tool_call_id: str) -> ToolMessage:
    payload = {
        "trace_step": result.step,
        "records": [record.model_dump() for record in result.records],
        "aggregates": result.aggregates,
        "truncated": result.truncated,
        "guidance": result.guidance,
    }
    return ToolMessage(content=json.dumps(payload), tool_call_id=tool_call_id)


class ToolsNode:
    """Runs the model's tool calls and records each result as a numbered step for the verifier."""

    def __init__(self, tools: ToolService) -> None:
        self._tools = tools

    def __call__(self, state: AgentState) -> dict:
        results = list(state.get("results", []))
        replies = []
        for call in pending_tool_calls(state["messages"]):
            try:
                result = self._tools.dispatch(call["name"], call["args"], step=len(results))
            except (ToolArgsError, UnknownToolError) as error:
                replies.append(ToolMessage(content=str(error), tool_call_id=call["id"], status="error"))
                continue
            results.append(result)
            replies.append(_tool_message(result, call["id"]))
        return {"messages": replies, "results": results}
