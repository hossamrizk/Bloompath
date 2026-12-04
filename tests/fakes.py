from itertools import count
from typing import Any

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, ToolMessage
from langchain_core.outputs import ChatGeneration, ChatResult

_ids = count()


def call(tool: str, /, **args: Any) -> AIMessage:
    """An AI message that calls one tool."""
    return AIMessage(content="", tool_calls=[{"name": tool, "args": args, "id": f"call_{next(_ids)}", "type": "tool_call"}])


def submit(**args: Any) -> AIMessage:
    return call("submit_answer", **args)


def _require_tool_responses(messages: list[BaseMessage]) -> None:
    """Mirror the OpenAI API rule: every assistant tool call must be answered by a tool message."""
    answered = {m.tool_call_id for m in messages if isinstance(m, ToolMessage)}
    for message in messages:
        for tool_call in getattr(message, "tool_calls", None) or []:
            if tool_call["id"] not in answered:
                raise ValueError(f"tool_call_ids did not have response messages: {tool_call['id']}")


class ScriptedChatModel(BaseChatModel):
    """Replays a fixed list of replies (or raises scripted exceptions); records what it was bound with and sent."""

    script: list[Any]
    position: int = 0
    bound_tools: list[dict] = []
    bind_kwargs: dict = {}
    received: list[list[BaseMessage]] = []

    @property
    def _llm_type(self) -> str:
        return "scripted"

    def bind_tools(self, tools, **kwargs):
        self.bound_tools = list(tools)
        self.bind_kwargs = kwargs
        return self

    def _generate(self, messages, stop=None, run_manager=None, **kwargs) -> ChatResult:
        self.received.append(list(messages))
        _require_tool_responses(messages)
        if self.position >= len(self.script):
            raise AssertionError("scripted model ran out of replies")
        reply = self.script[self.position]
        self.position += 1
        if isinstance(reply, Exception):
            raise reply
        return ChatResult(generations=[ChatGeneration(message=reply)])
