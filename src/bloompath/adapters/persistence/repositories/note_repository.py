from datetime import date

from sqlalchemy import Select, or_, select

from bloompath.adapters.persistence.models import Case, Client, Note, Staff
from bloompath.adapters.persistence.repositories.base import BaseRepository, date_between, equals
from bloompath.domain.models import Record


def _note_query() -> Select:
    return (
        select(
            Note.id,
            Note.case_id,
            Note.author_staff_id,
            Note.created_on,
            Note.body,
            Case.client_id,
            Client.full_name.label("client_name"),
            Staff.name.label("staff_name"),
        )
        .join(Case, Case.id == Note.case_id)
        .join(Client, Client.id == Case.client_id)
        .join(Staff, Staff.id == Note.author_staff_id)
    )


class NoteRepository(BaseRepository):
    table = "notes"

    def search(
        self,
        keywords: list[str],
        *,
        client_id: int | None = None,
        case_id: int | None = None,
        date_from: date | None = None,
        date_to: date | None = None,
    ) -> list[Record]:
        """Notes containing ANY keyword, case-insensitive; date bounds are inclusive."""
        terms = [k.strip() for k in keywords if k.strip()]
        if not terms:
            return []
        conditions = [
            or_(*(Note.body.icontains(term, autoescape=True) for term in terms)),
            *equals((Case.client_id, client_id), (Note.case_id, case_id)),
            *date_between(Note.created_on, date_from, date_to),
        ]
        return self._records(_note_query().where(*conditions).order_by(Note.created_on, Note.id))

    def for_case(self, case_id: int) -> list[Record]:
        return self._records(_note_query().where(Note.case_id == case_id).order_by(Note.created_on, Note.id))
