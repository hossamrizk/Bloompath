from sqlalchemy import select

from bloompath.adapters.persistence.models import Staff
from bloompath.adapters.persistence.repositories.base import BaseRepository
from bloompath.domain.models import Record


class StaffRepository(BaseRepository):
    table = "staff"

    def search_by_name(self, name: str) -> list[Record]:
        """Staff whose name contains `name`, case-insensitive."""
        name = name.strip()
        if not name:
            return []
        query = select(Staff.__table__).where(Staff.name.icontains(name, autoescape=True)).order_by(Staff.id)
        return self._records(query)

    def list_names(self) -> list[str]:
        with self._engine.connect() as conn:
            return sorted(conn.scalars(select(Staff.name)).all())
