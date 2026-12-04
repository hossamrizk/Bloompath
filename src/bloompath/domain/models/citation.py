from typing import Annotated, Literal

from pydantic import BaseModel, Field

from bloompath.domain.models.record import TableName


class RecordCitation(BaseModel):
    """A specific record, and the fields of it, that support the answer."""

    kind: Literal["record"] = "record"
    table: TableName
    id: int
    fields: list[str] = Field(default_factory=list)

    @property
    def ref(self) -> str:
        return f"{self.table}:{self.id}"


class QueryCitation(BaseModel):
    """A whole tool call (by trace step) that supports the answer, e.g. a count or an empty result."""

    kind: Literal["query"] = "query"
    trace_step: int


Citation = Annotated[RecordCitation | QueryCitation, Field(discriminator="kind")]
