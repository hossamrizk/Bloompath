from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from bloompath.adapters.persistence.models.base import Base


class Staff(Base):
    __tablename__ = "staff"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    role: Mapped[str] = mapped_column(String(50))
