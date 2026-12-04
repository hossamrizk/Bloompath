from pydantic import BaseModel, ConfigDict, Field

from bloompath.domain.models import AnswerResponse


class AskRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    question: str = Field(min_length=1, max_length=1000, examples=["How many open cases does Sara have?"])
    thread_id: str | None = Field(
        None,
        pattern=r"^[A-Za-z0-9_-]{1,100}$",
        description="Continue an earlier conversation. Omit to start a new one; the response returns its id.",
    )


class AskResponse(AnswerResponse):
    thread_id: str


class HealthResponse(BaseModel):
    status: str
    llm_configured: bool
