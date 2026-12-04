from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from bloompath.domain.models import ActivityType, CaseStatus, EntityKind

Keyword = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)]


class StrictArgs(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class LookupArgs(StrictArgs):
    kind: EntityKind
    name: str = Field(min_length=1, max_length=100, description="Full or partial name.")


class FindCasesArgs(StrictArgs):
    status: CaseStatus | None = None
    staff_id: int | None = None
    program_id: int | None = None
    client_id: int | None = None
    opened_from: date | None = Field(None, description="Inclusive, YYYY-MM-DD.")
    opened_to: date | None = Field(None, description="Inclusive, YYYY-MM-DD.")


class CaseDetailArgs(StrictArgs):
    case_id: int


class ListActivitiesArgs(StrictArgs):
    client_id: int | None = None
    case_id: int | None = None
    staff_id: int | None = None
    program_id: int | None = None
    activity_type: ActivityType | None = None
    date_from: date | None = Field(None, description="Inclusive, YYYY-MM-DD.")
    date_to: date | None = Field(None, description="Inclusive, YYYY-MM-DD.")


class CountCasesArgs(FindCasesArgs):
    group_by: Literal["status", "staff", "program", "none"] = "none"


class SearchNotesArgs(StrictArgs):
    keywords: list[Keyword] = Field(min_length=1, max_length=5, description="A note matches if it contains ANY keyword.")
    client_id: int | None = None
    case_id: int | None = None
    date_from: date | None = Field(None, description="Inclusive, YYYY-MM-DD.")
    date_to: date | None = Field(None, description="Inclusive, YYYY-MM-DD.")


class StaleCasesArgs(StrictArgs):
    days: int = Field(30, ge=1, le=365, description="Window in days counted back from today.")
