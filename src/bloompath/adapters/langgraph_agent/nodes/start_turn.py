from bloompath.adapters.langgraph_agent.state import AgentState


def start_turn(state: AgentState) -> dict:
    """Each user message starts with no tool results and a fresh step count."""
    return {"results": [], "iterations": 0}
