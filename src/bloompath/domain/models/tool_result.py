from pydantic import BaseModel, ConfigDict

from bloompath.domain.models.record import Record


class ToolResult(BaseModel):
    """What one tool call returned; `step` is its position in the request's trace."""

    model_config = ConfigDict(frozen=True)

    step: int
    tool: str
    args: dict
    records: list[Record]
    aggregates: dict[str, int] | None = None
    truncated: bool = False
