from dataclasses import dataclass
from datetime import date
from typing import Protocol

from bloompath.domain.models import ActivityType, CaseStatus, Record


class ClientRepository(Protocol):
    def search_by_name(self, name: str) -> list[Record]: ...

    def list_names(self) -> list[str]: ...


class StaffRepository(Protocol):
    def search_by_name(self, name: str) -> list[Record]: ...

    def list_names(self) -> list[str]: ...


class ProgramRepository(Protocol):
    def search_by_name(self, name: str) -> list[Record]: ...

    def list_names(self) -> list[str]: ...


class CaseRepository(Protocol):
    def find(
        self,
        *,
        status: CaseStatus | None = None,
        staff_id: int | None = None,
        program_id: int | None = None,
        client_id: int | None = None,
        opened_from: date | None = None,
        opened_to: date | None = None,
    ) -> list[Record]: ...

    def get_by_id(self, case_id: int) -> Record | None: ...

    def status_history(self, case_id: int) -> list[Record]: ...


class ActivityRepository(Protocol):
    def find(
        self,
        *,
        client_id: int | None = None,
        case_id: int | None = None,
        staff_id: int | None = None,
        program_id: int | None = None,
        activity_type: ActivityType | None = None,
        date_from: date | None = None,
        date_to: date | None = None,
    ) -> list[Record]: ...


class NoteRepository(Protocol):
    def search(
        self,
        keywords: list[str],
        *,
        client_id: int | None = None,
        case_id: int | None = None,
        date_from: date | None = None,
        date_to: date | None = None,
    ) -> list[Record]: ...

    def for_case(self, case_id: int) -> list[Record]: ...


@dataclass(frozen=True)
class Repositories:
    clients: ClientRepository
    staff: StaffRepository
    programs: ProgramRepository
    cases: CaseRepository
    activities: ActivityRepository
    notes: NoteRepository
