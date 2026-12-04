from pydantic import BaseModel, ConfigDict

from bloompath.domain.models.record import Record


class ToolResult(BaseModel):
    """What one tool call returned; `step` is its position in the request's trace.

    `guidance` is an instruction computed in code for the model to read with the result,
    for conditions the tool can detect deterministically (an ambiguous name, the window used).
    """

    model_config = ConfigDict(frozen=True)

    step: int
    tool: str
    args: dict
    records: list[Record]
    aggregates: dict[str, int] | None = None
    truncated: bool = False
    guidance: str | None = None
