from sqlalchemy import ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from bloompath.adapters.persistence.models.base import Base


class Note(Base):
    __tablename__ = "notes"
    __table_args__ = (Index("idx_notes_case", "case_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    case_id: Mapped[int] = mapped_column(ForeignKey("cases.id"))
    author_staff_id: Mapped[int] = mapped_column(ForeignKey("staff.id"))
    created_on: Mapped[str] = mapped_column(String(10))
    body: Mapped[str] = mapped_column(Text)
