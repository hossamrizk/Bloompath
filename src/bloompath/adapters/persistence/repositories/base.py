from datetime import date

from sqlalchemy import ColumnElement, Engine, Select

from bloompath.domain.models import Record, TableName


def equals(*pairs: tuple[ColumnElement, object]) -> list[ColumnElement[bool]]:
    """`column == value` for every pair whose value is not None."""
    return [column == value for column, value in pairs if value is not None]


def date_between(column: ColumnElement, start: date | None, end: date | None) -> list[ColumnElement[bool]]:
    """Inclusive bounds over ISO-8601 date strings."""
    conditions = []
    if start is not None:
        conditions.append(column >= start.isoformat())
    if end is not None:
        conditions.append(column <= end.isoformat())
    return conditions


class BaseRepository:
    table: TableName

    def __init__(self, engine: Engine) -> None:
        self._engine = engine

    def _records(self, query: Select, table: TableName | None = None) -> list[Record]:
        with self._engine.connect() as conn:
            rows = conn.execute(query).mappings().all()
        return [Record(table=table or self.table, id=row["id"], fields=dict(row)) for row in rows]

    def _first(self, query: Select) -> Record | None:
        records = self._records(query.limit(1))
        return records[0] if records else None
