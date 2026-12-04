from langchain_core.language_models.chat_models import BaseChatModel
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph

from bloompath.adapters.langgraph_agent.nodes import AgentNode, GiveUpNode, ToolsNode, VerifyNode, start_turn
from bloompath.adapters.langgraph_agent.prompts import SYSTEM_PROMPT
from bloompath.adapters.langgraph_agent.routing import AGENT, GIVE_UP, START_TURN, TOOLS, VERIFY, Router
from bloompath.adapters.langgraph_agent.state import AgentState
from bloompath.adapters.langgraph_agent.tool_schemas import build_tool_schemas
from bloompath.application.tools import ToolService


def make_graph(
    llm: BaseChatModel,
    tools: ToolService,
    max_iterations: int,
    checkpointer: BaseCheckpointSaver | None = None,
) -> CompiledStateGraph:
    """start_turn -> agent -> (tools -> agent)* -> verify | give_up."""
    model = llm.bind_tools(build_tool_schemas(tools), tool_choice="required")
    system_prompt = SYSTEM_PROMPT.format(today=tools.today.isoformat())

    graph = StateGraph(AgentState)
    graph.add_node(START_TURN, start_turn)
    graph.add_node(AGENT, AgentNode(model, system_prompt))
    graph.add_node(TOOLS, ToolsNode(tools))
    graph.add_node(VERIFY, VerifyNode(tools))
    graph.add_node(GIVE_UP, GiveUpNode(max_iterations))

    graph.add_edge(START, START_TURN)
    graph.add_edge(START_TURN, AGENT)
    graph.add_conditional_edges(AGENT, Router(max_iterations), [TOOLS, VERIFY, GIVE_UP])
    graph.add_edge(TOOLS, AGENT)
    graph.add_edge(VERIFY, END)
    graph.add_edge(GIVE_UP, END)
    return graph.compile(checkpointer=checkpointer)
