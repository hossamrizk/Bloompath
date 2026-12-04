"""SQLAlchemy ORM models (persistence adapter only; the domain never imports these).

Dates are stored as ISO-8601 TEXT, so they compare correctly as strings and
come back as plain strings in `Record.fields`.
"""

from __future__ import annotations

from sqlalchemy import CheckConstraint, ForeignKey, Index, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

CASE_STATUSES = ("open", "on_hold", "closed", "referred_out")
ACTIVITY_TYPES = ("intake", "check_in", "home_visit", "referral", "workshop")


def _in(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({', '.join(repr(v) for v in values)})"


class Base(DeclarativeBase):
    pass


class Staff(Base):
    __tablename__ = "staff"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    role: Mapped[str] = mapped_column(String(50))


class Program(Base):
    __tablename__ = "programs"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    description: Mapped[str] = mapped_column(Text)


class Client(Base):
    __tablename__ = "clients"

    id: Mapped[int] = mapped_column(primary_key=True)
    first_name: Mapped[str] = mapped_column(String(100))
    last_name: Mapped[str] = mapped_column(String(100))
    date_of_birth: Mapped[str] = mapped_column(String(10))
    enrolled_on: Mapped[str] = mapped_column(String(10))


class Case(Base):
    __tablename__ = "cases"
    __table_args__ = (
        CheckConstraint(_in("status", CASE_STATUSES), name="ck_cases_status"),
        Index("idx_cases_staff", "assigned_staff_id", "status"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    client_id: Mapped[int] = mapped_column(ForeignKey("clients.id"))
    program_id: Mapped[int] = mapped_column(ForeignKey("programs.id"))
    assigned_staff_id: Mapped[int] = mapped_column(ForeignKey("staff.id"))
    status: Mapped[str] = mapped_column(String(20))
    opened_on: Mapped[str] = mapped_column(String(10))
    closed_on: Mapped[str | None] = mapped_column(String(10))


class CaseStatusHistory(Base):
    __tablename__ = "case_status_history"
    __table_args__ = (CheckConstraint(_in("status", CASE_STATUSES), name="ck_history_status"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    case_id: Mapped[int] = mapped_column(ForeignKey("cases.id"))
    status: Mapped[str] = mapped_column(String(20))
    changed_on: Mapped[str] = mapped_column(String(10))
    changed_by_staff_id: Mapped[int] = mapped_column(ForeignKey("staff.id"))


class ServiceActivity(Base):
    __tablename__ = "service_activities"
    __table_args__ = (
        CheckConstraint(_in("activity_type", ACTIVITY_TYPES), name="ck_activity_type"),
        Index("idx_activities_case", "case_id", "activity_date"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    case_id: Mapped[int] = mapped_column(ForeignKey("cases.id"))
    staff_id: Mapped[int] = mapped_column(ForeignKey("staff.id"))
    activity_type: Mapped[str] = mapped_column(String(20))
    activity_date: Mapped[str] = mapped_column(String(10))
    duration_minutes: Mapped[int]


class Note(Base):
    __tablename__ = "notes"
    __table_args__ = (Index("idx_notes_case", "case_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    case_id: Mapped[int] = mapped_column(ForeignKey("cases.id"))
    author_staff_id: Mapped[int] = mapped_column(ForeignKey("staff.id"))
    created_on: Mapped[str] = mapped_column(String(10))
    body: Mapped[str] = mapped_column(Text)
