"""Entry point for LangGraph Studio (`langgraph dev`); the API does not import this module."""

from bloompath.adapters.llm.factory import build_llm
from bloompath.adapters.langgraph_agent.graph import make_graph
from bloompath.composition import build_tool_service, ensure_database
from bloompath.infra.config import get_settings

settings = get_settings()
ensure_database(settings)
graph = make_graph(build_llm(settings), build_tool_service(settings), settings.max_iterations)
