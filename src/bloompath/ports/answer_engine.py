from typing import Protocol

from bloompath.domain.models import AnswerResponse


class AnswerEngineUnavailable(RuntimeError):
    """The answering service could not run (LLM or data store failure); not the user's fault."""


class AnswerEngine(Protocol):
    def answer(self, question: str, thread_id: str) -> AnswerResponse:
        """Answer `question` as the next turn of the conversation identified by `thread_id`."""
        ...
