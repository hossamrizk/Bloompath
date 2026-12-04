from bloompath.adapters.langgraph_agent.messages import pending_tool_calls
from bloompath.adapters.langgraph_agent.state import AgentState
from bloompath.adapters.langgraph_agent.tool_schemas import SUBMIT_ANSWER

START_TURN = "start_turn"
AGENT = "agent"
TOOLS = "tools"
VERIFY = "verify"
GIVE_UP = "give_up"


class Router:
    """Where to go after the agent: verify a final answer, stop at the step limit, or run tools."""

    def __init__(self, max_iterations: int) -> None:
        self._max_iterations = max_iterations

    def __call__(self, state: AgentState) -> str:
        calls = pending_tool_calls(state["messages"])
        if not calls or any(call["name"] == SUBMIT_ANSWER for call in calls):
            return VERIFY
        if state.get("iterations", 0) >= self._max_iterations:
            return GIVE_UP
        return TOOLS
