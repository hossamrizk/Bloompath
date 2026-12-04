"""SQLAlchemy implementation of the CaseRepository port, over a read-only SQLite file.

Read-only by construction: the engine opens the file with `mode=ro`, so any
write fails at the driver. Queries are built with SQLAlchemy Core, so every
value is a bound parameter; name/keyword matching uses `icontains(...,
autoescape=True)`, so user-supplied '%' and '_' match literally.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

from sqlalchemy import ColumnElement, Engine, Select, create_engine, or_, select

from bloompath.adapters.persistence.models import (
    Case,
    CaseStatusHistory,
    Client,
    Note,
    Program,
    ServiceActivity,
    Staff,
)
from bloompath.domain.models import ActivityType, CaseStatus, EntityKind, Record, TableName

_client_full_name = Client.first_name + " " + Client.last_name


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
            _client_full_name.label("client_name"),
            Staff.name.label("staff_name"),
            Program.name.label("program_name"),
        )
        .join(Client, Client.id == Case.client_id)
        .join(Staff, Staff.id == Case.assigned_staff_id)
        .join(Program, Program.id == Case.program_id)
    )


def _activity_query() -> Select:
    return (
        select(
            ServiceActivity.id,
            ServiceActivity.case_id,
            ServiceActivity.staff_id,
            ServiceActivity.activity_type,
            ServiceActivity.activity_date,
            ServiceActivity.duration_minutes,
            Case.client_id,
            Case.program_id,
            _client_full_name.label("client_name"),
            Staff.name.label("staff_name"),
            Program.name.label("program_name"),
        )
        .join(Case, Case.id == ServiceActivity.case_id)
        .join(Client, Client.id == Case.client_id)
        .join(Staff, Staff.id == ServiceActivity.staff_id)
        .join(Program, Program.id == Case.program_id)
    )


def _note_query() -> Select:
    return (
        select(
            Note.id,
            Note.case_id,
            Note.author_staff_id,
            Note.created_on,
            Note.body,
            Case.client_id,
            _client_full_name.label("client_name"),
            Staff.name.label("staff_name"),
        )
        .join(Case, Case.id == Note.case_id)
        .join(Client, Client.id == Case.client_id)
        .join(Staff, Staff.id == Note.author_staff_id)
    )


def _history_query() -> Select:
    return select(
        CaseStatusHistory.id,
        CaseStatusHistory.case_id,
        CaseStatusHistory.status,
        CaseStatusHistory.changed_on,
        CaseStatusHistory.changed_by_staff_id,
        Staff.name.label("staff_name"),
    ).join(Staff, Staff.id == CaseStatusHistory.changed_by_staff_id)


def _filters(*pairs: tuple[ColumnElement, object]) -> list[ColumnElement[bool]]:
    """`column == value` for every pair whose value is not None."""
    return [column == value for column, value in pairs if value is not None]


def _date_range(column, start: date | None, end: date | None) -> list[ColumnElement[bool]]:
    """Inclusive bounds; dates are stored as ISO strings, which sort chronologically."""
    conditions = []
    if start is not None:
        conditions.append(column >= start.isoformat())
    if end is not None:
        conditions.append(column <= end.isoformat())
    return conditions


class SqliteCaseRepository:
    def __init__(self, db_path: Path) -> None:
        self._engine: Engine = create_engine(
            f"sqlite:///file:{Path(db_path)}?mode=ro&uri=true",
            connect_args={"check_same_thread": False},  # FastAPI may call from worker threads
        )

    def _records(self, table: TableName, query: Select) -> list[Record]:
        with self._engine.connect() as conn:
            rows = conn.execute(query).mappings().all()
        return [Record(table=table, id=row["id"], fields=dict(row)) for row in rows]

    # --- port methods ---------------------------------------------------------

    def lookup(self, kind: EntityKind, name: str) -> list[Record]:
        name = name.strip()
        if not name:
            return []
        if kind == "client":
            columns, table, entity = [Client.first_name, Client.last_name, _client_full_name], "clients", Client
        elif kind == "staff":
            columns, table, entity = [Staff.name], "staff", Staff
        else:
            columns, table, entity = [Program.name], "programs", Program
        match = or_(*(col.icontains(name, autoescape=True) for col in columns))
        return self._records(table, select(entity.__table__).where(match).order_by(entity.id))

    def find_cases(
        self,
        *,
        status: CaseStatus | None = None,
        staff_id: int | None = None,
        program_id: int | None = None,
        client_id: int | None = None,
        opened_from: date | None = None,
        opened_to: date | None = None,
    ) -> list[Record]:
        conditions = _filters(
            (Case.status, status),
            (Case.assigned_staff_id, staff_id),
            (Case.program_id, program_id),
            (Case.client_id, client_id),
        ) + _date_range(Case.opened_on, opened_from, opened_to)
        return self._records("cases", _case_query().where(*conditions).order_by(Case.id))

    def get_case_detail(self, case_id: int) -> list[Record]:
        case = self._records("cases", _case_query().where(Case.id == case_id))
        if not case:
            return []
        history = self._records(
            "case_status_history",
            _history_query()
            .where(CaseStatusHistory.case_id == case_id)
            .order_by(CaseStatusHistory.changed_on, CaseStatusHistory.id),
        )
        notes = self._records(
            "notes", _note_query().where(Note.case_id == case_id).order_by(Note.created_on, Note.id)
        )
        return case + history + self.list_activities(case_id=case_id) + notes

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
        conditions = _filters(
            (Case.client_id, client_id),
            (ServiceActivity.case_id, case_id),
            (ServiceActivity.staff_id, staff_id),
            (Case.program_id, program_id),
            (ServiceActivity.activity_type, activity_type),
        ) + _date_range(ServiceActivity.activity_date, date_from, date_to)
        query = _activity_query().where(*conditions).order_by(ServiceActivity.activity_date, ServiceActivity.id)
        return self._records("service_activities", query)

    def search_notes(
        self,
        keywords: list[str],
        *,
        client_id: int | None = None,
        case_id: int | None = None,
        date_from: date | None = None,
        date_to: date | None = None,
    ) -> list[Record]:
        terms = [k.strip() for k in keywords if k.strip()]
        if not terms:
            return []
        conditions = [
            or_(*(Note.body.icontains(t, autoescape=True) for t in terms)),
            *_filters((Case.client_id, client_id), (Note.case_id, case_id)),
            *_date_range(Note.created_on, date_from, date_to),
        ]
        return self._records("notes", _note_query().where(*conditions).order_by(Note.created_on, Note.id))

    def entity_names(self) -> list[str]:
        with self._engine.connect() as conn:
            names = [n for row in conn.execute(select(Client.first_name, Client.last_name)) for n in row]
            names += conn.scalars(select(Staff.name)).all()
            names += conn.scalars(select(Program.name)).all()
        return sorted(set(names))
