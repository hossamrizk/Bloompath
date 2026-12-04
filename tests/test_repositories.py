import sqlite3
from datetime import date

import pytest
from sqlalchemy import text
from sqlalchemy.exc import OperationalError

from bloompath.adapters.persistence.seed import build_database


def test_two_marias(clients):
    assert {r.id for r in clients.search_by_name("maria")} == {3, 7}


def test_full_name_search_is_unambiguous(clients):
    assert [r.id for r in clients.search_by_name("Maria Lopez")] == [3]


def test_client_search_special_chars(clients):
    assert [r.fields["last_name"] for r in clients.search_by_name("O'Brien")] == ["O'Brien"]
    assert clients.search_by_name("%") == []
    assert clients.search_by_name("_") == []
    assert clients.search_by_name("   ") == []


def test_client_record_ref(clients):
    assert clients.search_by_name("Daniel Kim")[0].ref == "clients:5"


def test_client_names(clients):
    assert {"Maria", "Lopez", "O'Brien"} <= set(clients.list_names())


def test_only_one_sara_on_staff(staff):
    assert [r.id for r in staff.search_by_name("Sara")] == [1]


def test_staff_names(staff):
    assert "Sara Ahmed" in staff.list_names()


def test_program_search(programs):
    assert [r.fields["name"] for r in programs.search_by_name("housing")] == ["Housing Support"]


def test_program_names(programs):
    assert set(programs.list_names()) == {"Housing Support", "Employment Readiness", "Youth Mentoring"}


def test_sara_has_three_open_cases(cases):
    assert len(cases.find(status="open", staff_id=1)) == 3


def test_each_maria_has_one_case(cases):
    assert len(cases.find(client_id=3)) == 1
    assert len(cases.find(client_id=7)) == 1


def test_case_records_carry_display_names(cases):
    case = cases.find(client_id=3)[0]
    assert case.table == "cases"
    assert case.fields["client_name"] == "Maria Lopez"
    assert {"staff_name", "program_name", "status", "opened_on"} <= case.fields.keys()


def test_case_opened_date_range(cases):
    opened = cases.find(opened_from=date(2026, 9, 1), opened_to=date(2026, 9, 15))
    assert {c.fields["opened_on"] for c in opened} == {"2026-09-01", "2026-09-15"}


def test_get_case_by_id(cases):
    assert cases.get_by_id(3).fields["client_name"] == "Maria Lopez"
    assert cases.get_by_id(999) is None


def test_status_history_in_order(cases):
    history = cases.status_history(3)
    assert [h.table for h in history] == ["case_status_history"] * 3
    assert [h.fields["status"] for h in history] == ["open", "on_hold", "open"]


def test_daniel_october_activities_inclusive(activities):
    acts = activities.find(client_id=5, date_from=date(2026, 10, 1), date_to=date(2026, 10, 31))
    assert len(acts) == 2
    assert "2026-10-31" in {a.fields["activity_date"] for a in acts}
    assert all(a.fields["client_id"] == 5 for a in acts)


def test_activity_type_filter(activities):
    acts = activities.find(activity_type="intake")
    assert acts and all(a.fields["activity_type"] == "intake" for a in acts)


def test_transportation_notes(notes):
    found = notes.search(["transportation"])
    assert len(found) == 3 and len({n.fields["client_id"] for n in found}) == 2


def test_notes_match_any_keyword_case_insensitive(notes):
    assert len(notes.search(["TRANSPORTATION", "missed appointment"])) > len(notes.search(["transportation"]))


def test_notes_search_ignores_blank_keywords(notes):
    assert notes.search(["  "]) == []


def test_notes_for_case(notes):
    assert [n.fields["case_id"] for n in notes.for_case(3)] == [3, 3, 3]


def _last_activity(activities, case_id):
    dates = [a.fields["activity_date"] for a in activities.find(case_id=case_id)]
    return max(dates) if dates else None


def test_exactly_two_open_cases_stale_since_oct_31(cases, activities):
    stale = [c for c in cases.find(status="open") if (_last_activity(activities, c.id) or "") < "2026-10-31"]
    assert len(stale) == 2
    assert any(_last_activity(activities, c.id) is None for c in stale)


def test_one_open_case_last_active_exactly_on_boundary(cases, activities):
    assert sum(_last_activity(activities, c.id) == "2026-10-31" for c in cases.find(status="open")) == 1


def test_no_sensitive_columns(db_path):
    with sqlite3.connect(db_path) as conn:
        tables = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")]
        columns = {c[1] for t in tables for c in conn.execute(f"PRAGMA table_info({t})")}
    assert not columns & {"income", "diagnosis", "ssn", "medical_history"}


def test_engine_is_read_only(engine):
    with pytest.raises(OperationalError, match="readonly"):
        with engine.begin() as conn:
            conn.execute(text("DELETE FROM clients"))


def test_build_database_overwrites(tmp_path):
    path = tmp_path / "x.db"
    build_database(path)
    build_database(path)
    with sqlite3.connect(path) as conn:
        assert conn.execute("SELECT COUNT(*) FROM clients WHERE id = 3").fetchone()[0] == 1
