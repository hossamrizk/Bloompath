from typing import Annotated, TypedDict

from langchain_core.messages import AnyMessage
from langgraph.graph.message import add_messages

from bloompath.domain.models import AnswerResponse, ToolResult


class AgentState(TypedDict, total=False):
    """Graph state. `results` and `iterations` belong to the current turn only."""

    messages: Annotated[list[AnyMessage], add_messages]
    results: list[ToolResult]
    iterations: int
    response: AnswerResponse
