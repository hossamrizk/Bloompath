from langchain_core.messages import SystemMessage
from langchain_core.runnables import Runnable

from bloompath.adapters.langgraph_agent.state import AgentState


class AgentNode:
    """Asks the model for its next step: a data tool call or submit_answer."""

    def __init__(self, model: Runnable, system_prompt: str) -> None:
        self._model = model
        self._system_prompt = system_prompt

    def __call__(self, state: AgentState) -> dict:
        reply = self._model.invoke([SystemMessage(self._system_prompt), *state["messages"]])
        return {"messages": [reply], "iterations": state.get("iterations", 0) + 1}
