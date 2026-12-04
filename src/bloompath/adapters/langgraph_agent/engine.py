import json
import logging
import time

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import HumanMessage
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.checkpoint.memory import InMemorySaver

from bloompath.adapters.langgraph_agent.graph import make_graph
from bloompath.application.tools import ToolService
from bloompath.domain.models import AnswerResponse
from bloompath.ports.answer_engine import AnswerEngineUnavailable

logger = logging.getLogger("bloompath.engine")


class LangGraphAnswerEngine:
    """The AnswerEngine port implemented with a LangGraph agent.

    Conversations are kept per `thread_id` by the checkpointer. The default InMemorySaver
    is lost on restart and not shared between processes; inject a persistent saver
    (e.g. Postgres or SQLite) for production.
    """

    def __init__(
        self,
        llm: BaseChatModel,
        tools: ToolService,
        max_iterations: int,
        checkpointer: BaseCheckpointSaver | None = None,
    ) -> None:
        self._graph = make_graph(llm, tools, max_iterations, checkpointer=checkpointer or InMemorySaver())
        self._recursion_limit = 2 * max_iterations + 5

    def answer(self, question: str, thread_id: str) -> AnswerResponse:
        started = time.perf_counter()
        config = {"configurable": {"thread_id": thread_id}, "recursion_limit": self._recursion_limit}
        try:
            state = self._graph.invoke({"messages": [HumanMessage(question)]}, config)
        except Exception as error:
            logger.exception("answer engine failed")
            raise AnswerEngineUnavailable("The answering service is unavailable") from error

        response: AnswerResponse = state["response"]
        self._log(response, state.get("iterations", 0), started)
        return response

    @staticmethod
    def _log(response: AnswerResponse, iterations: int, started: float) -> None:
        logger.info(
            json.dumps(
                {
                    "event": "answer",
                    "status": response.status,
                    "tools": [step.tool for step in response.trace],
                    "iterations": iterations,
                    "latency_ms": round((time.perf_counter() - started) * 1000),
                    "verification_errors": len(response.verification_errors),
                }
            )
        )
