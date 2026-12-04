from sqlalchemy import or_, select

from bloompath.adapters.persistence.models import Client
from bloompath.adapters.persistence.repositories.base import BaseRepository
from bloompath.domain.models import Record


class ClientRepository(BaseRepository):
    table = "clients"

    def search_by_name(self, name: str) -> list[Record]:
        """Clients whose first, last or full name contains `name`, case-insensitive."""
        name = name.strip()
        if not name:
            return []
        match = or_(
            Client.first_name.icontains(name, autoescape=True),
            Client.last_name.icontains(name, autoescape=True),
            Client.full_name.icontains(name, autoescape=True),
        )
        return self._records(select(Client.__table__).where(match).order_by(Client.id))

    def list_names(self) -> list[str]:
        with self._engine.connect() as conn:
            rows = conn.execute(select(Client.first_name, Client.last_name)).all()
        return sorted({name for row in rows for name in row})
