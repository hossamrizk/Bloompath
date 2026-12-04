"""Seed facts the rest of the system (and the demo) relies on, checked through the repository."""

import sqlite3
from datetime import date

import pytest
from sqlalchemy import text
from sqlalchemy.exc import OperationalError

from bloompath.adapters.persistence.seed import build_database


# --- lookup -----------------------------------------------------------------

def test_two_marias(repo):
    assert {r.id for r in repo.lookup("client", "maria")} == {3, 7}


def test_full_name_lookup_is_unambiguous(repo):
    assert [r.id for r in repo.lookup("client", "Maria Lopez")] == [3]


def test_only_one_sara_on_staff(repo):
    assert [r.id for r in repo.lookup("staff", "Sara")] == [1]


def test_program_lookup(repo):
    assert [r.fields["name"] for r in repo.lookup("program", "housing")] == ["Housing Support"]


def test_lookup_special_chars(repo):
    assert [r.fields["last_name"] for r in repo.lookup("client", "O'Brien")] == ["O'Brien"]
    assert repo.lookup("client", "%") == []
    assert repo.lookup("client", "_") == []


def test_record_ref(repo):
    assert repo.lookup("client", "Daniel Kim")[0].ref == "clients:5"


# --- cases ------------------------------------------------------------------

def test_sara_has_three_open_cases(repo):
    assert len(repo.find_cases(status="open", staff_id=1)) == 3


def test_each_maria_has_one_case(repo):
    assert len(repo.find_cases(client_id=3)) == 1
    assert len(repo.find_cases(client_id=7)) == 1


def test_case_records_carry_display_names(repo):
    case = repo.find_cases(client_id=3)[0]
    assert case.table == "cases"
    assert case.fields["client_name"] == "Maria Lopez"
    assert {"staff_name", "program_name", "status", "opened_on"} <= case.fields.keys()


def test_case_detail(repo):
    case_id = repo.find_cases(client_id=3)[0].id
    recs = repo.get_case_detail(case_id)
    assert recs[0].table == "cases" and recs[0].id == case_id
    assert {r.table for r in recs} >= {"case_status_history", "service_activities", "notes"}


def test_case_detail_unknown_case_is_empty(repo):
    assert repo.get_case_detail(999) == []


# --- activities ---------------------------------------------------------------

def test_daniel_october_activities_inclusive(repo):
    acts = repo.list_activities(client_id=5, date_from=date(2026, 10, 1), date_to=date(2026, 10, 31))
    assert len(acts) == 2
    assert "2026-10-31" in {a.fields["activity_date"] for a in acts}  # boundary is inclusive
    assert all(a.fields["client_id"] == 5 for a in acts)


def test_activity_type_filter(repo):
    acts = repo.list_activities(activity_type="intake")
    assert acts and all(a.fields["activity_type"] == "intake" for a in acts)


# --- notes ------------------------------------------------------------------

def test_transportation_notes(repo):
    notes = repo.search_notes(["transportation"])
    assert len(notes) == 3 and len({n.fields["client_id"] for n in notes}) == 2


def test_notes_match_any_keyword_case_insensitive(repo):
    both = repo.search_notes(["TRANSPORTATION", "missed appointment"])
    assert len(both) > len(repo.search_notes(["transportation"]))


# --- staleness facts used by the follow-up question (Task 3) ----------------

def _last_activity(repo, case_id):
    dates = [a.fields["activity_date"] for a in repo.list_activities(case_id=case_id)]
    return max(dates) if dates else None


def test_exactly_two_open_cases_stale_since_oct_31(repo):
    open_cases = repo.find_cases(status="open")
    stale = [c for c in open_cases if (_last_activity(repo, c.id) or "") < "2026-10-31"]
    assert len(stale) == 2
    assert any(_last_activity(repo, c.id) is None for c in stale)


def test_one_open_case_last_active_exactly_on_boundary(repo):
    assert sum(_last_activity(repo, c.id) == "2026-10-31" for c in repo.find_cases(status="open")) == 1


# --- schema and safety ------------------------------------------------------

def test_no_sensitive_columns(db_path):
    with sqlite3.connect(db_path) as conn:
        tables = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")]
        columns = {c[1] for t in tables for c in conn.execute(f"PRAGMA table_info({t})")}
    assert not columns & {"income", "diagnosis", "ssn", "medical_history"}


def test_db_is_read_only(repo):
    with pytest.raises(OperationalError, match="readonly"):
        with repo._engine.begin() as conn:
            conn.execute(text("DELETE FROM clients"))


def test_entity_names(repo):
    names = repo.entity_names()
    assert {"Maria", "Lopez", "Sara Ahmed", "Housing Support"} <= set(names)


def test_build_database_overwrites(tmp_path):
    path = tmp_path / "x.db"
    build_database(path)
    build_database(path)  # must not fail on existing file / duplicate rows
    with sqlite3.connect(path) as conn:
        assert conn.execute("SELECT COUNT(*) FROM clients WHERE id = 3").fetchone()[0] == 1
