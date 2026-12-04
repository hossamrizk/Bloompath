from datetime import date

import pytest

from bloompath.application.tools import ToolArgsError, ToolService, UnknownToolError

TOOL_NAMES = [
    "lookup_entities",
    "find_cases",
    "get_case_detail",
    "list_activities",
    "count_cases",
    "search_notes",
    "cases_without_recent_activity",
]


def test_specs_names(tools):
    assert [s.name for s in tools.specs()] == TOOL_NAMES


def test_every_spec_has_description_and_strict_schema(tools):
    for spec in tools.specs():
        assert spec.description
        assert spec.args_model.model_config.get("extra") == "forbid"


def test_result_echoes_step_tool_and_args(tools):
    r = tools.dispatch("find_cases", {"status": "open", "staff_id": 1}, step=4)
    assert (r.step, r.tool, r.args) == (4, "find_cases", {"status": "open", "staff_id": 1})


@pytest.mark.parametrize(
    "kind,name,table,ids",
    [("client", "maria", "clients", [3, 7]), ("staff", "sara", "staff", [1]), ("program", "youth", "programs", [3])],
)
def test_lookup_dispatches_by_kind(tools, kind, name, table, ids):
    r = tools.dispatch("lookup_entities", {"kind": kind, "name": name}, step=0)
    assert [(rec.table, rec.id) for rec in r.records] == [(table, i) for i in ids]


def test_find_cases(tools):
    r = tools.dispatch("find_cases", {"status": "open", "staff_id": 1}, step=0)
    assert len(r.records) == 3 and all(rec.table == "cases" for rec in r.records)


def test_case_detail_order(tools):
    tables = [rec.table for rec in tools.dispatch("get_case_detail", {"case_id": 3}, step=0).records]
    assert tables[0] == "cases"
    assert tables[1:] == sorted(
        tables[1:], key=["case_status_history", "service_activities", "notes"].index
    )
    assert {"case_status_history", "service_activities", "notes"} <= set(tables)


def test_unknown_case_is_empty_not_error(tools):
    assert tools.dispatch("get_case_detail", {"case_id": 999}, step=0).records == []


def test_list_activities_parses_dates(tools):
    r = tools.dispatch(
        "list_activities", {"client_id": 5, "date_from": "2026-10-01", "date_to": "2026-10-31"}, step=0
    )
    assert len(r.records) == 2


def test_search_notes(tools):
    r = tools.dispatch("search_notes", {"keywords": ["transportation"]}, step=0)
    assert len(r.records) == 3


def test_count_cases_by_status_for_sara(tools):
    r = tools.dispatch("count_cases", {"group_by": "status", "staff_id": 1}, step=0)
    assert r.aggregates["open"] == 3
    assert r.aggregates["total"] == sum(v for k, v in r.aggregates.items() if k != "total")


def test_count_cases_group_labels_are_names(tools):
    by_staff = tools.dispatch("count_cases", {"group_by": "staff", "status": "open"}, step=0).aggregates
    assert by_staff["Sara Ahmed"] == 3
    by_program = tools.dispatch("count_cases", {"group_by": "program"}, step=0).aggregates
    assert set(by_program) == {"Housing Support", "Employment Readiness", "Youth Mentoring", "total"}


def test_count_cases_none_is_total_only(tools):
    assert tools.dispatch("count_cases", {"group_by": "none"}, step=0).aggregates == {"total": 16}


def test_counts_are_not_affected_by_row_cap(repos):
    r = ToolService(repos, today=date(2026, 11, 30), max_rows=2).dispatch("count_cases", {"group_by": "none"}, step=0)
    assert r.aggregates == {"total": 16}
    assert len(r.records) == 2 and r.truncated


def test_stale_cases_boundary(tools):
    r = tools.dispatch("cases_without_recent_activity", {"days": 30}, step=1)
    assert sorted(rec.id for rec in r.records) == [11, 13]
    assert r.step == 1


def test_stale_cases_default_window_is_30_days(tools):
    r = tools.dispatch("cases_without_recent_activity", {}, step=0)
    assert sorted(rec.id for rec in r.records) == [11, 13]


def test_stale_cases_depend_on_today(repos):
    later = ToolService(repos, today=date(2026, 12, 31), max_rows=50)
    assert len(later.dispatch("cases_without_recent_activity", {"days": 30}, step=0).records) > 2


def test_stale_cases_tell_the_model_which_window_was_used(tools):
    r = tools.dispatch("cases_without_recent_activity", {}, step=0)
    assert "since 2026-10-31" in r.guidance and "last 30 days" in r.guidance


def test_ambiguous_lookup_tells_the_model_to_ask_which_one(tools):
    r = tools.dispatch("lookup_entities", {"kind": "client", "name": "Maria"}, step=0)
    assert "2 clients match 'Maria'" in r.guidance
    assert "needs_clarification" in r.guidance


def test_unambiguous_lookup_has_no_guidance(tools):
    assert tools.dispatch("lookup_entities", {"kind": "client", "name": "Maria Lopez"}, step=0).guidance is None


def test_truncation(repos):
    r = ToolService(repos, today=date(2026, 11, 30), max_rows=2).dispatch("find_cases", {}, step=0)
    assert len(r.records) == 2 and r.truncated


def test_not_truncated_under_cap(tools):
    assert tools.dispatch("find_cases", {"client_id": 3}, step=0).truncated is False


@pytest.mark.parametrize(
    "name,args",
    [
        ("find_cases", {"status": "pending"}),
        ("find_cases", {"sql": "DROP TABLE clients"}),
        ("find_cases", {"opened_from": "last month"}),
        ("lookup_entities", {"kind": "client", "name": ""}),
        ("lookup_entities", {"kind": "case", "name": "x"}),
        ("search_notes", {"keywords": []}),
        ("search_notes", {"keywords": ["a", "b", "c", "d", "e", "f"]}),
        ("cases_without_recent_activity", {"days": 0}),
        ("count_cases", {"group_by": "client_id"}),
        ("get_case_detail", {}),
    ],
)
def test_bad_args_rejected(tools, name, args):
    with pytest.raises(ToolArgsError):
        tools.dispatch(name, args, step=0)


def test_unknown_tool(tools):
    with pytest.raises(UnknownToolError):
        tools.dispatch("run_sql", {}, step=0)


def test_entity_names_union(tools):
    names = set(tools.entity_names())
    assert {"Maria", "Lopez", "Sara Ahmed", "Housing Support"} <= names


def test_today_exposed(tools):
    assert tools.today == date(2026, 11, 30)
