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

    status: Status = Field(description="answered | needs_clarification | refused | general. Always required.")
    answer: str = Field(
        description="Always required: the short sentence shown to the user, for every status "
        "(for a refusal, a polite explanation; for a clarification, the question)."
    )
    citations: list[Citation] = Field(
        default_factory=list,
        description="Required when status is answered: every record ({table, id, fields}) or tool step "
        "({trace_step}) from THIS turn's tool results that supports the answer.",
    )
    clarification: Clarification | None = Field(
        None,
        description="Required when status is needs_clarification: the question plus one option "
        "{label, table, id} for every matching record returned by a tool.",
    )
    refusal_reason: str | None = Field(
        None, description="Required when status is refused: why the records cannot answer this reliably."
    )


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
