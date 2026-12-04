from sqlalchemy import CheckConstraint, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from bloompath.adapters.persistence.models.base import CASE_STATUSES, Base, in_values


class Case(Base):
    __tablename__ = "cases"
    __table_args__ = (
        CheckConstraint(in_values("status", CASE_STATUSES), name="ck_cases_status"),
        Index("idx_cases_staff", "assigned_staff_id", "status"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    client_id: Mapped[int] = mapped_column(ForeignKey("clients.id"))
    program_id: Mapped[int] = mapped_column(ForeignKey("programs.id"))
    assigned_staff_id: Mapped[int] = mapped_column(ForeignKey("staff.id"))
    status: Mapped[str] = mapped_column(String(20))
    opened_on: Mapped[str] = mapped_column(String(10))
    closed_on: Mapped[str | None] = mapped_column(String(10))
