from sqlalchemy import CheckConstraint, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from bloompath.adapters.persistence.models.base import CASE_STATUSES, Base, in_values


class CaseStatusHistory(Base):
    __tablename__ = "case_status_history"
    __table_args__ = (CheckConstraint(in_values("status", CASE_STATUSES), name="ck_history_status"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    case_id: Mapped[int] = mapped_column(ForeignKey("cases.id"))
    status: Mapped[str] = mapped_column(String(20))
    changed_on: Mapped[str] = mapped_column(String(10))
    changed_by_staff_id: Mapped[int] = mapped_column(ForeignKey("staff.id"))
