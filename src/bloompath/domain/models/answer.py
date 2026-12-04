from typing import Literal

from pydantic import BaseModel, Field

from bloompath.domain.models.citation import Citation
from bloompath.domain.models.record import Record, TableName

Status = Literal["answered", "needs_clarification", "refused", "general"]


class ClarificationOption(BaseModel):
    label: str
    table: TableName
    id: int

    @property
    def ref(self) -> str:
        return f"{self.table}:{self.id}"


class Clarification(BaseModel):
    question: str
    options: list[ClarificationOption] = Field(default_factory=list)


class AnswerDraft(BaseModel):
    """The structured answer the language model submits; untrusted until verified."""

    status: Status
    answer: str
    citations: list[Citation] = Field(default_factory=list)
    clarification: Clarification | None = None
    refusal_reason: str | None = None


class TraceStep(BaseModel):
    step: int
    tool: str
    args: dict
    returned_ids: list[str]
    truncated: bool = False


class AnswerResponse(BaseModel):
    """The verified answer returned to the user."""

    status: Status
    answer: str
    items: list[Record] = Field(default_factory=list)
    citations: list[Citation] = Field(default_factory=list)
    clarification: Clarification | None = None
    refusal_reason: str | None = None
    verification_errors: list[str] = Field(default_factory=list)
    trace: list[TraceStep] = Field(default_factory=list)
