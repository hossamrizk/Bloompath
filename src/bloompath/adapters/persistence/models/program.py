from sqlalchemy import String, Text
from sqlalchemy.orm import Mapped, mapped_column

from bloompath.adapters.persistence.models.base import Base


class Program(Base):
    __tablename__ = "programs"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    description: Mapped[str] = mapped_column(Text)
