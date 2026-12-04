from pydantic import ValidationError

from bloompath.adapters.langgraph_agent.messages import close_pending_tool_calls, latest_question, pending_tool_calls
from bloompath.adapters.langgraph_agent.state import AgentState
from bloompath.adapters.langgraph_agent.tool_schemas import SUBMIT_ANSWER
from bloompath.application.tools import ToolService
from bloompath.domain.models import AnswerDraft, AnswerResponse
from bloompath.domain.verifier import reject, verify

NO_STRUCTURED_ANSWER = "model did not submit a structured answer"


class VerifyNode:
    """Turns the model's submit_answer call into a verified response."""

    def __init__(self, tools: ToolService) -> None:
        self._tools = tools

    def __call__(self, state: AgentState) -> dict:
        response = self._check(state)
        closing = close_pending_tool_calls(state["messages"], f"Answer recorded with status {response.status}.")
        return {"response": response, "messages": closing}

    def _check(self, state: AgentState) -> AnswerResponse:
        results = state.get("results", [])
        submit = next((c for c in pending_tool_calls(state["messages"]) if c["name"] == SUBMIT_ANSWER), None)
        if submit is None:
            return reject("verification_failed", [NO_STRUCTURED_ANSWER], results)
        try:
            draft = AnswerDraft.model_validate(submit["args"])
        except ValidationError as error:
            errors = [f"{'.'.join(str(p) for p in e['loc'])}: {e['msg']}" for e in error.errors()]
            return reject("verification_failed", errors, results)
        return verify(
            draft,
            results,
            question=latest_question(state["messages"]),
            entity_names=self._tools.entity_names(),
        )
