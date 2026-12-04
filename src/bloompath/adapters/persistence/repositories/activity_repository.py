from datetime import date

from sqlalchemy import select

from bloompath.adapters.persistence.models import Case, Client, Program, ServiceActivity, Staff
from bloompath.adapters.persistence.repositories.base import BaseRepository, date_between, equals
from bloompath.domain.models import ActivityType, Record


class ActivityRepository(BaseRepository):
    table = "service_activities"

    def find(
        self,
        *,
        client_id: int | None = None,
        case_id: int | None = None,
        staff_id: int | None = None,
        program_id: int | None = None,
        activity_type: ActivityType | None = None,
        date_from: date | None = None,
        date_to: date | None = None,
    ) -> list[Record]:
        """Service activities matching every given filter; date bounds are inclusive."""
        conditions = equals(
            (Case.client_id, client_id),
            (ServiceActivity.case_id, case_id),
            (ServiceActivity.staff_id, staff_id),
            (Case.program_id, program_id),
            (ServiceActivity.activity_type, activity_type),
        ) + date_between(ServiceActivity.activity_date, date_from, date_to)
        query = (
            select(
                ServiceActivity.id,
                ServiceActivity.case_id,
                ServiceActivity.staff_id,
                ServiceActivity.activity_type,
                ServiceActivity.activity_date,
                ServiceActivity.duration_minutes,
                Case.client_id,
                Case.program_id,
                Client.full_name.label("client_name"),
                Staff.name.label("staff_name"),
                Program.name.label("program_name"),
            )
            .join(Case, Case.id == ServiceActivity.case_id)
            .join(Client, Client.id == Case.client_id)
            .join(Staff, Staff.id == ServiceActivity.staff_id)
            .join(Program, Program.id == Case.program_id)
            .where(*conditions)
            .order_by(ServiceActivity.activity_date, ServiceActivity.id)
        )
        return self._records(query)
