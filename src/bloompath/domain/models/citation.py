from typing import Annotated, Any, Literal

from pydantic import BaseModel, Discriminator, Field, Tag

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


def _citation_kind(value: Any) -> str:
    if isinstance(value, dict):
        return value.get("kind") or ("query" if "trace_step" in value else "record")
    return getattr(value, "kind", "record")


Citation = Annotated[
    Annotated[RecordCitation, Tag("record")] | Annotated[QueryCitation, Tag("query")],
    Discriminator(_citation_kind),
]
