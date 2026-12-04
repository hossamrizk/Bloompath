"""Core data shapes shared by every layer. Plain Pydantic, no framework imports."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict

TableName = Literal[
    "clients",
    "staff",
    "programs",
    "cases",
    "case_status_history",
    "service_activities",
    "notes",
]
CaseStatus = Literal["open", "on_hold", "closed", "referred_out"]
ActivityType = Literal["intake", "check_in", "home_visit", "referral", "workshop"]
EntityKind = Literal["client", "staff", "program"]

FieldValue = str | int | None


class Record(BaseModel):
    """One row returned from the data store, always addressable by table and id."""

    model_config = ConfigDict(frozen=True)

    table: TableName
    id: int
    fields: dict[str, FieldValue]

    @property
    def ref(self) -> str:
        return f"{self.table}:{self.id}"


class ToolResult(BaseModel):
    """What one tool call returned; `step` is its position in the request's trace."""

    model_config = ConfigDict(frozen=True)

    step: int
    tool: str
    args: dict
    records: list[Record]
    aggregates: dict[str, int] | None = None
    truncated: bool = False
