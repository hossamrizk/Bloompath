from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, timedelta
from typing import NamedTuple

from pydantic import BaseModel, ValidationError

from bloompath.application.tools.args import (
    CaseDetailArgs,
    CountCasesArgs,
    FindCasesArgs,
    ListActivitiesArgs,
    LookupArgs,
    SearchNotesArgs,
    StaleCasesArgs,
)
from bloompath.application.tools.errors import ToolArgsError, UnknownToolError
from bloompath.domain.models import Record, ToolResult
from bloompath.ports.repositories import Repositories


class Outcome(NamedTuple):
    records: list[Record]
    aggregates: dict[str, int] | None = None
    guidance: str | None = None


GROUP_LABEL_FIELD = {"status": "status", "staff": "staff_name", "program": "program_name"}
KIND_PLURAL = {"client": "clients", "staff": "staff members", "program": "programs"}


@dataclass(frozen=True)
class ToolSpec:
    name: str
    description: str
    args_model: type[BaseModel]


@dataclass(frozen=True)
class _Tool:
    spec: ToolSpec
    run: Callable[[BaseModel], Outcome]


def _format_validation_error(error: ValidationError) -> str:
    return "; ".join(f"{'.'.join(str(p) for p in e['loc']) or 'args'}: {e['msg']}" for e in error.errors())


class ToolService:
    """The only operations the language model may perform: read-only, typed, and computed in code."""

    def __init__(self, repos: Repositories, *, today: date, max_rows: int) -> None:
        self._repos = repos
        self.today = today
        self._max_rows = max_rows
        self._tools = {
            tool.spec.name: tool
            for tool in [
                _Tool(
                    ToolSpec(
                        "lookup_entities",
                        "Find clients, staff or programs by full or partial name. Returns ALL matches; "
                        "if more than one matches, ask the user which one they mean.",
                        LookupArgs,
                    ),
                    self._lookup_entities,
                ),
                _Tool(
                    ToolSpec(
                        "find_cases",
                        "List cases filtered by status, assigned staff, program, client or opened-date range.",
                        FindCasesArgs,
                    ),
                    self._find_cases,
                ),
                _Tool(
                    ToolSpec(
                        "get_case_detail",
                        "One case with its status history, service activities and notes.",
                        CaseDetailArgs,
                    ),
                    self._get_case_detail,
                ),
                _Tool(
                    ToolSpec(
                        "list_activities",
                        "List service activities filtered by client, case, staff, program, type or date range.",
                        ListActivitiesArgs,
                    ),
                    self._list_activities,
                ),
                _Tool(
                    ToolSpec(
                        "count_cases",
                        "Count cases, optionally grouped by status, staff or program. Use this for any "
                        "'how many' question instead of counting rows yourself.",
                        CountCasesArgs,
                    ),
                    self._count_cases,
                ),
                _Tool(
                    ToolSpec(
                        "search_notes",
                        "Search case notes for keywords (case-insensitive, matches ANY keyword).",
                        SearchNotesArgs,
                    ),
                    self._search_notes,
                ),
                _Tool(
                    ToolSpec(
                        "cases_without_recent_activity",
                        "Open cases with no service activity in the last N days (default 30), "
                        "including open cases with no activity at all.",
                        StaleCasesArgs,
                    ),
                    self._cases_without_recent_activity,
                ),
            ]
        }

    def specs(self) -> list[ToolSpec]:
        return [tool.spec for tool in self._tools.values()]

    def dispatch(self, name: str, args: dict, step: int) -> ToolResult:
        tool = self._tools.get(name)
        if tool is None:
            raise UnknownToolError(f"Unknown tool '{name}'. Available: {', '.join(self._tools)}")
        try:
            parsed = tool.spec.args_model.model_validate(args)
        except ValidationError as error:
            raise ToolArgsError(f"Invalid arguments for {name}: {_format_validation_error(error)}") from error

        outcome = Outcome(*tool.run(parsed))
        return ToolResult(
            step=step,
            tool=name,
            args=parsed.model_dump(mode="json", exclude_none=True),
            records=outcome.records[: self._max_rows],
            aggregates=outcome.aggregates,
            truncated=len(outcome.records) > self._max_rows,
            guidance=outcome.guidance,
        )

    def entity_names(self) -> list[str]:
        repos = self._repos
        return sorted(set(repos.clients.list_names() + repos.staff.list_names() + repos.programs.list_names()))

    def _lookup_entities(self, args: LookupArgs) -> Outcome:
        repository = {"client": self._repos.clients, "staff": self._repos.staff, "program": self._repos.programs}
        matches = repository[args.kind].search_by_name(args.name)
        guidance = None
        if len(matches) > 1:
            guidance = (
                f"{len(matches)} {KIND_PLURAL[args.kind]} match '{args.name}'. Unless the user's question "
                "already says which one, do not continue: submit needs_clarification with each of them as an option."
            )
        return Outcome(matches, guidance=guidance)

    def _find_cases(self, args: FindCasesArgs) -> Outcome:
        return self._repos.cases.find(**args.model_dump(include=set(FindCasesArgs.model_fields))), None

    def _get_case_detail(self, args: CaseDetailArgs) -> Outcome:
        case = self._repos.cases.get_by_id(args.case_id)
        if case is None:
            return [], None
        return [
            case,
            *self._repos.cases.status_history(args.case_id),
            *self._repos.activities.find(case_id=args.case_id),
            *self._repos.notes.for_case(args.case_id),
        ], None

    def _list_activities(self, args: ListActivitiesArgs) -> Outcome:
        return self._repos.activities.find(**args.model_dump()), None

    def _count_cases(self, args: CountCasesArgs) -> Outcome:
        cases = self._repos.cases.find(**args.model_dump(include=set(FindCasesArgs.model_fields)))
        aggregates: dict[str, int] = {}
        if args.group_by != "none":
            label_field = GROUP_LABEL_FIELD[args.group_by]
            aggregates = dict(sorted(Counter(str(c.fields[label_field]) for c in cases).items()))
        aggregates["total"] = len(cases)
        return cases, aggregates

    def _search_notes(self, args: SearchNotesArgs) -> Outcome:
        filters = args.model_dump(exclude={"keywords"})
        return self._repos.notes.search(args.keywords, **filters), None

    def _cases_without_recent_activity(self, args: StaleCasesArgs) -> Outcome:
        cutoff = self.today - timedelta(days=args.days)
        recently_active = {a.fields["case_id"] for a in self._repos.activities.find(date_from=cutoff)}
        stale = []
        for case in self._repos.cases.find(status="open"):
            if case.id in recently_active:
                continue
            dates = [a.fields["activity_date"] for a in self._repos.activities.find(case_id=case.id)]
            last_activity = max(dates) if dates else None
            stale.append(case.model_copy(update={"fields": {**case.fields, "last_activity_date": last_activity}}))
        guidance = (
            f"Window used: no activity since {cutoff.isoformat()} (the last {args.days} days). "
            "State this window in the answer."
        )
        return Outcome(stale, guidance=guidance)
