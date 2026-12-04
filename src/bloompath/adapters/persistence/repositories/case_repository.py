from datetime import date

from sqlalchemy import Select, select

from bloompath.adapters.persistence.models import Case, CaseStatusHistory, Client, Program, Staff
from bloompath.adapters.persistence.repositories.base import BaseRepository, date_between, equals
from bloompath.domain.models import CaseStatus, Record


def _case_query() -> Select:
    return (
        select(
            Case.id,
            Case.client_id,
            Case.program_id,
            Case.assigned_staff_id,
            Case.status,
            Case.opened_on,
            Case.closed_on,
            Client.full_name.label("client_name"),
            Staff.name.label("staff_name"),
            Program.name.label("program_name"),
        )
        .join(Client, Client.id == Case.client_id)
        .join(Staff, Staff.id == Case.assigned_staff_id)
        .join(Program, Program.id == Case.program_id)
    )


class CaseRepository(BaseRepository):
    table = "cases"

    def find(
        self,
        *,
        status: CaseStatus | None = None,
        staff_id: int | None = None,
        program_id: int | None = None,
        client_id: int | None = None,
        opened_from: date | None = None,
        opened_to: date | None = None,
    ) -> list[Record]:
        conditions = equals(
            (Case.status, status),
            (Case.assigned_staff_id, staff_id),
            (Case.program_id, program_id),
            (Case.client_id, client_id),
        ) + date_between(Case.opened_on, opened_from, opened_to)
        return self._records(_case_query().where(*conditions).order_by(Case.id))

    def get_by_id(self, case_id: int) -> Record | None:
        return self._first(_case_query().where(Case.id == case_id))

    def status_history(self, case_id: int) -> list[Record]:
        """Status changes for a case, oldest first."""
        query = (
            select(
                CaseStatusHistory.id,
                CaseStatusHistory.case_id,
                CaseStatusHistory.status,
                CaseStatusHistory.changed_on,
                CaseStatusHistory.changed_by_staff_id,
                Staff.name.label("staff_name"),
            )
            .join(Staff, Staff.id == CaseStatusHistory.changed_by_staff_id)
            .where(CaseStatusHistory.case_id == case_id)
            .order_by(CaseStatusHistory.changed_on, CaseStatusHistory.id)
        )
        return self._records(query, table="case_status_history")
