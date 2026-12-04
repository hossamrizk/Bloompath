"""Fictional case-management dataset.

Hand-written so the facts are known and testable. Deliberate features:
- two clients named Maria (3 and 7) -> name ambiguity
- staff 1 (Sara Ahmed) has exactly 3 open cases
- Daniel Kim (client 5) has 2 activities in October 2026, one on the 31st
- 3 notes mention "transportation", across 2 clients
- with today = 2026-11-30: exactly 2 open cases have no activity on/after
  2026-10-31 (case 11 has none at all), and case 10's last activity is
  exactly 2026-10-31 (the boundary)

The schema comes from the Alembic migrations (single source of truth); this
module only inserts rows.

Run: python -m bloompath.adapters.persistence.seed [--db PATH]
"""

from __future__ import annotations

import argparse
from pathlib import Path

from sqlalchemy import create_engine, event, insert

from bloompath.adapters.persistence.migrations_runner import upgrade_to_head
from bloompath.adapters.persistence.models import (
    Case,
    CaseStatusHistory,
    Client,
    Note,
    Program,
    ServiceActivity,
    Staff,
)

STAFF = [
    (1, "Sara Ahmed", "case_manager"),
    (2, "James Okafor", "case_manager"),
    (3, "Lina Haddad", "program_coordinator"),
    (4, "Tom Becker", "case_manager"),
    (5, "Priya Nair", "youth_mentor"),
    (6, "Omar Farouk", "employment_specialist"),
]

PROGRAMS = [
    (1, "Housing Support", "Helps clients find and keep stable housing."),
    (2, "Employment Readiness", "Job-search coaching, workshops and certifications."),
    (3, "Youth Mentoring", "One-to-one mentoring for young people and their families."),
]

CLIENTS = [
    (1, "Aisha", "Rahman", "1988-03-14", "2025-11-01"),
    (2, "Carlos", "Mendez", "1979-07-22", "2026-07-14"),
    (3, "Maria", "Lopez", "1991-01-09", "2026-05-20"),
    (4, "Grace", "Chen", "2009-05-30", "2026-02-10"),
    (5, "Daniel", "Kim", "1995-11-02", "2026-09-01"),
    (6, "Liam", "O'Brien", "1983-08-17", "2026-04-11"),
    (7, "Maria", "Santos", "2010-02-25", "2026-08-05"),
    (8, "Fatima", "Yusuf", "1990-12-12", "2026-10-20"),
    (9, "Ethan", "Brooks", "2008-09-04", "2026-03-03"),
    (10, "Nadia", "Petrova", "1986-04-19", "2026-09-15"),
    (11, "Samuel", "Osei", "1975-06-08", "2026-08-18"),
    (12, "Hannah", "Weber", "1993-10-27", "2026-01-20"),
    (13, "Jamal", "Carter", "2011-01-15", "2026-07-01"),
    (14, "Sofia", "Rossi", "1987-02-03", "2026-03-09"),
    (15, "Yusuf", "Demir", "1981-09-21", "2026-06-25"),
]

# (id, client_id, program_id, assigned_staff_id, status, opened_on, closed_on)
CASES = [
    (1, 1, 1, 1, "open", "2026-06-02", None),
    (2, 2, 2, 6, "open", "2026-07-14", None),
    (3, 3, 1, 1, "open", "2026-05-20", None),
    (4, 4, 3, 5, "closed", "2026-02-10", "2026-08-30"),
    (5, 5, 2, 6, "open", "2026-09-01", None),
    (6, 6, 1, 2, "on_hold", "2026-04-11", None),
    (7, 7, 3, 5, "open", "2026-08-05", None),
    (8, 8, 1, 1, "open", "2026-10-20", None),
    (9, 9, 3, 5, "referred_out", "2026-03-03", "2026-07-01"),
    (10, 10, 2, 4, "open", "2026-09-15", None),
    (11, 11, 1, 2, "open", "2026-08-18", None),
    (12, 12, 2, 4, "closed", "2026-01-20", "2026-06-15"),
    (13, 13, 3, 3, "open", "2026-07-01", None),
    (14, 14, 1, 2, "closed", "2026-03-09", "2026-09-30"),
    (15, 15, 2, 6, "on_hold", "2026-06-25", None),
    (16, 1, 2, 4, "closed", "2025-11-01", "2026-02-28"),
]

# (case_id, status, changed_on, changed_by_staff_id); ids assigned on insert
STATUS_HISTORY = [
    (1, "open", "2026-06-02", 1),
    (2, "open", "2026-07-14", 6),
    (3, "open", "2026-05-20", 1),
    (3, "on_hold", "2026-07-01", 1),
    (3, "open", "2026-08-15", 1),
    (4, "open", "2026-02-10", 5),
    (4, "closed", "2026-08-30", 5),
    (5, "open", "2026-09-01", 6),
    (6, "open", "2026-04-11", 2),
    (6, "on_hold", "2026-07-15", 2),
    (7, "open", "2026-08-05", 5),
    (8, "open", "2026-10-20", 1),
    (9, "open", "2026-03-03", 5),
    (9, "referred_out", "2026-07-01", 5),
    (10, "open", "2026-09-15", 4),
    (11, "open", "2026-08-18", 2),
    (12, "open", "2026-01-20", 4),
    (12, "closed", "2026-06-15", 4),
    (13, "open", "2026-07-01", 3),
    (14, "open", "2026-03-09", 2),
    (14, "closed", "2026-09-30", 2),
    (15, "open", "2026-06-25", 6),
    (15, "on_hold", "2026-09-01", 6),
    (16, "open", "2025-11-01", 4),
    (16, "closed", "2026-02-28", 4),
]

# (case_id, staff_id, activity_type, activity_date, duration_minutes)
ACTIVITIES = [
    (1, 1, "intake", "2026-06-02", 60),
    (1, 1, "home_visit", "2026-09-10", 90),
    (1, 1, "check_in", "2026-11-12", 30),
    (2, 6, "intake", "2026-07-14", 60),
    (2, 6, "workshop", "2026-10-02", 120),
    (2, 6, "check_in", "2026-11-20", 30),
    (3, 1, "intake", "2026-05-20", 60),
    (3, 1, "home_visit", "2026-08-22", 90),
    (3, 1, "referral", "2026-10-15", 20),
    (3, 1, "check_in", "2026-11-24", 30),
    (4, 5, "intake", "2026-02-10", 45),
    (4, 5, "check_in", "2026-05-12", 30),
    (4, 5, "check_in", "2026-08-20", 30),
    (5, 6, "intake", "2026-09-01", 60),
    (5, 6, "check_in", "2026-10-07", 30),
    (5, 6, "workshop", "2026-10-31", 120),
    (5, 6, "check_in", "2026-11-18", 30),
    (6, 2, "intake", "2026-04-11", 60),
    (6, 2, "home_visit", "2026-06-30", 90),
    (7, 5, "intake", "2026-08-05", 45),
    (7, 5, "check_in", "2026-09-30", 30),
    (7, 5, "check_in", "2026-11-06", 30),
    (8, 1, "intake", "2026-10-20", 60),
    (8, 1, "home_visit", "2026-11-27", 90),
    (9, 5, "intake", "2026-03-03", 45),
    (9, 5, "referral", "2026-06-20", 20),
    (10, 4, "intake", "2026-09-15", 60),
    (10, 4, "check_in", "2026-10-31", 30),
    # case 11: deliberately no activities
    (12, 4, "intake", "2026-01-20", 60),
    (12, 4, "workshop", "2026-04-14", 120),
    (13, 3, "intake", "2026-07-01", 45),
    (13, 3, "check_in", "2026-09-12", 30),
    (14, 2, "intake", "2026-03-09", 60),
    (14, 2, "check_in", "2026-07-21", 30),
    (15, 6, "intake", "2026-06-25", 60),
    (15, 6, "check_in", "2026-08-12", 30),
    (16, 4, "intake", "2025-11-01", 60),
    (16, 4, "workshop", "2026-01-15", 120),
]

# (case_id, author_staff_id, created_on, body)
NOTES = [
    (1, 1, "2026-06-02",
     "Intake completed. Client is staying with a relative and needs stable housing within 60 days."),
    (1, 1, "2026-09-10",
     "Home visit: unit inspection scheduled. Client reports transportation issues getting to the housing office."),
    (1, 1, "2026-11-12",
     "Check-in: transportation voucher approved; client attended the housing office appointment."),
    (3, 1, "2026-05-20", "Intake: client requested help with rent arrears. Landlord contact on file."),
    (3, 1, "2026-07-01", "Case placed on hold while client is travelling for a family matter."),
    (3, 1, "2026-11-24", "Check-in: rent arrears plan agreed with landlord. Next review in December."),
    (5, 6, "2026-10-07", "Missed appointment on 2026-10-03; rescheduled. Client says the bus route changed."),
    (5, 6, "2026-10-31", "Attended CV workshop. Strong interest in warehouse roles."),
    (7, 5, "2026-09-30", "Mentoring session: school attendance improving. Parent engaged."),
    (10, 4, "2026-10-31",
     "Transportation costs are the main barrier to attending interviews; referred to travel fund."),
    (13, 3, "2026-09-12",
     "Missed appointment again; two attempts to reach the family by phone were unsuccessful."),
    (11, 2, "2026-08-18", "Case opened from referral. Intake visit not yet scheduled."),
    (6, 2, "2026-07-15", "Placed on hold: client entered a residential program for 90 days."),
    (8, 1, "2026-11-27", "Home visit completed; housing application submitted."),
    (2, 6, "2026-11-20", "Check-in: completed forklift certification; job search ongoing."),
]


def _rows(columns: tuple[str, ...], rows: list[tuple]) -> list[dict]:
    return [dict(zip(columns, row, strict=True)) for row in rows]


def build_database(path: Path) -> None:
    """Create (or recreate) the SQLite database at `path`: run migrations, then insert the dataset."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.unlink(missing_ok=True)

    url = f"sqlite:///{path}"
    upgrade_to_head(url)

    engine = create_engine(url)
    event.listen(engine, "connect", lambda conn, _: conn.execute("PRAGMA foreign_keys = ON"))
    try:
        with engine.begin() as conn:
            conn.execute(insert(Staff), _rows(("id", "name", "role"), STAFF))
            conn.execute(insert(Program), _rows(("id", "name", "description"), PROGRAMS))
            conn.execute(
                insert(Client),
                _rows(("id", "first_name", "last_name", "date_of_birth", "enrolled_on"), CLIENTS),
            )
            conn.execute(
                insert(Case),
                _rows(
                    ("id", "client_id", "program_id", "assigned_staff_id", "status", "opened_on", "closed_on"),
                    CASES,
                ),
            )
            conn.execute(
                insert(CaseStatusHistory),
                _rows(("case_id", "status", "changed_on", "changed_by_staff_id"), STATUS_HISTORY),
            )
            conn.execute(
                insert(ServiceActivity),
                _rows(("case_id", "staff_id", "activity_type", "activity_date", "duration_minutes"), ACTIVITIES),
            )
            conn.execute(insert(Note), _rows(("case_id", "author_staff_id", "created_on", "body"), NOTES))
    finally:
        engine.dispose()


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Build the fictional BloomPath SQLite database.")
    parser.add_argument("--db", type=Path, help="Output path (default: BLOOMPATH_DB_PATH)")
    args = parser.parse_args(argv)

    if args.db is None:
        from bloompath.infra.config import get_settings  # entry point: settings read here only

        args.db = get_settings().db_path
    build_database(args.db)
    print(f"Seeded {args.db}")


if __name__ == "__main__":
    main()
