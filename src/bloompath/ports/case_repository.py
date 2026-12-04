"""Read-only access to case-management records."""

from __future__ import annotations

from datetime import date
from typing import Protocol

from bloompath.domain.models import ActivityType, CaseStatus, EntityKind, Record


class CaseRepository(Protocol):
    def lookup(self, kind: EntityKind, name: str) -> list[Record]:
        """All clients/staff/programs whose name contains `name` (case-insensitive)."""
        ...

    def find_cases(
        self,
        *,
        status: CaseStatus | None = None,
        staff_id: int | None = None,
        program_id: int | None = None,
        client_id: int | None = None,
        opened_from: date | None = None,
        opened_to: date | None = None,
    ) -> list[Record]: ...

    def get_case_detail(self, case_id: int) -> list[Record]:
        """The case first, then its status history, activities and notes. [] if unknown."""
        ...

    def list_activities(
        self,
        *,
        client_id: int | None = None,
        case_id: int | None = None,
        staff_id: int | None = None,
        program_id: int | None = None,
        activity_type: ActivityType | None = None,
        date_from: date | None = None,
        date_to: date | None = None,
    ) -> list[Record]:
        """Date bounds are inclusive."""
        ...

    def search_notes(
        self,
        keywords: list[str],
        *,
        client_id: int | None = None,
        case_id: int | None = None,
        date_from: date | None = None,
        date_to: date | None = None,
    ) -> list[Record]:
        """Notes containing ANY keyword, case-insensitive. Date bounds are inclusive."""
        ...

    def entity_names(self) -> list[str]:
        """Client first/last names, staff full names and program names."""
        ...
