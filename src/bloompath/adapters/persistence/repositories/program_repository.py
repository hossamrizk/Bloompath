from sqlalchemy import select

from bloompath.adapters.persistence.models import Program
from bloompath.adapters.persistence.repositories.base import BaseRepository
from bloompath.domain.models import Record


class ProgramRepository(BaseRepository):
    table = "programs"

    def search_by_name(self, name: str) -> list[Record]:
        """Programs whose name contains `name`, case-insensitive."""
        name = name.strip()
        if not name:
            return []
        query = select(Program.__table__).where(Program.name.icontains(name, autoescape=True)).order_by(Program.id)
        return self._records(query)

    def list_names(self) -> list[str]:
        with self._engine.connect() as conn:
            return sorted(conn.scalars(select(Program.name)).all())
