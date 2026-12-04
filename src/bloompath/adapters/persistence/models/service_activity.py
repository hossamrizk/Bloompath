from sqlalchemy import CheckConstraint, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from bloompath.adapters.persistence.models.base import ACTIVITY_TYPES, Base, in_values


class ServiceActivity(Base):
    __tablename__ = "service_activities"
    __table_args__ = (
        CheckConstraint(in_values("activity_type", ACTIVITY_TYPES), name="ck_activity_type"),
        Index("idx_activities_case", "case_id", "activity_date"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    case_id: Mapped[int] = mapped_column(ForeignKey("cases.id"))
    staff_id: Mapped[int] = mapped_column(ForeignKey("staff.id"))
    activity_type: Mapped[str] = mapped_column(String(20))
    activity_date: Mapped[str] = mapped_column(String(10))
    duration_minutes: Mapped[int]
