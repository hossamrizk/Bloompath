from typing import Any

from langchain_core.utils.function_calling import convert_to_openai_tool
from pydantic import BaseModel

from bloompath.application.tools import ToolService
from bloompath.domain.models import AnswerDraft

SUBMIT_ANSWER = "submit_answer"
SUBMIT_ANSWER_DESCRIPTION = (
    "Submit the final answer. Always call this to finish. The answer is checked against the tool results "
    "before the user sees it."
)


def _openai_tool(name: str, description: str, args_model: type[BaseModel]) -> dict[str, Any]:
    tool = convert_to_openai_tool(args_model)
    tool["function"]["name"] = name
    tool["function"]["description"] = description
    return tool


def build_tool_schemas(tools: ToolService) -> list[dict[str, Any]]:
    """The data tools from the ToolService, plus submit_answer, as OpenAI function schemas."""
    schemas = [_openai_tool(spec.name, spec.description, spec.args_model) for spec in tools.specs()]
    schemas.append(_openai_tool(SUBMIT_ANSWER, SUBMIT_ANSWER_DESCRIPTION, AnswerDraft))
    return schemas
