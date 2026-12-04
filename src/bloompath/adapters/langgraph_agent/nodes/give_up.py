from bloompath.adapters.langgraph_agent.messages import close_pending_tool_calls
from bloompath.adapters.langgraph_agent.state import AgentState
from bloompath.domain.verifier import reject


class GiveUpNode:
    """Ends the turn with a refusal when the model has not answered within the step limit."""

    def __init__(self, max_iterations: int) -> None:
        self._max_iterations = max_iterations

    def __call__(self, state: AgentState) -> dict:
        errors = [f"no answer after {self._max_iterations} model calls"]
        closing = close_pending_tool_calls(state["messages"], "Not executed: step limit reached.")
        return {"response": reject("step_limit", errors, state.get("results", [])), "messages": closing}
