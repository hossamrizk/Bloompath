# BloomPath Grounded Q&A — Design

Date: 2026-12-03 · Status: **approved** 2026-12-03 (rev 3: OpenAI, LangGraph, hexagonal, `general` status)

## 1. Intent and the why

This is a take-home exercise for BloomPath. They build integrations with workflow systems used by frontline teams (case managers, program staff). Those customers want to ask questions about their own operational data in plain language, and the answers have to be accurate, explainable and grounded in the records.

The hiring manager said the exercise is judged on:
1. **Code quality and production-readiness**
2. **How the candidate uses AI**: directing it, evaluating it, validating it, and being able to explain the result

Feature count is explicitly *not* a criterion. Every design choice below must be one the candidate can defend in a 10–15 minute recorded walkthrough.

## 2. Goals, non-goals, anti-goals

**Goals**
- A chat-style service. A user asks a question and gets back a **structured** answer.
- Facts come from **our code**, never from the model. The LLM's job is to understand the question, pick tools, and phrase the result.
- Every answer cites the records and fields behind it, and **the server checks those citations** before returning.
- At least 3 kinds of question, at least 1 ambiguous case handled with a clarifying question, and at least 1 refusal.
- Automated tests for the important behaviour, runnable without an API key.
- A README covering architecture, assumptions, tradeoffs, limitations and next steps, plus an AI-usage log.
- Fits in about 4–6 hours of effort.

**Non-goals**
- Auth, multi-tenancy, write operations, real integrations with workflow systems.
- Scale and performance work, or vector/semantic search.
- A polished frontend. One static page is enough.

**Anti-goals**: things that would make this a failure even if it "works"
- An answer that states a fact not present in a tool result, or an answer with no citations.
- Letting the model run arbitrary queries (SQL or otherwise) against the data.
- Count, filter or date arithmetic done by the LLM instead of code.
- Clever-but-unexplainable code, or a large surface area the candidate can't walk through.

## 3. Constraints
- Python 3.12 is available locally. The folder starts empty.
- The data is fictional and hand-authored, so it's small and deterministic.
- Submission is a private git repo shared with BloomPath.
- LLM: **OpenAI** with a small, cheap tool-calling model (the candidate has ~$4.81 of credit). It's reached through an OpenAI-compatible client, so Groq, OpenRouter or Gemini work by changing `LLM_BASE_URL`, `LLM_API_KEY` and `LLM_MODEL`. Unit tests never call the API. Set a spending limit on the OpenAI account.

## 4. Approaches considered

| Approach | Summary | Why / why not |
|---|---|---|
| A. Rules only | A regex/keyword parser maps a question to fixed query functions | Deterministic and easy to test, but brittle with free wording. It also has a weak AI story for an AI-over-data company. |
| B1. Whole dataset in the prompt | Put every record in context and let the model answer | Simplest option, but LLMs miscount and misfilter. It doesn't scale and sends all client data on every call. |
| B2. Model writes queries | Text-to-SQL or similar | Flexible, but the model "decides truth". Wrong queries give confident wrong answers, citations aren't guaranteed, and it's a security risk. |
| **C. Model calls tools we wrote (chosen)** | The LLM gets a small set of read-only, typed functions. Code returns rows with IDs, and the model composes a structured answer that we verify. | Natural language in, code-computed facts out. Citations can be checked mechanically, and it's easy to test and explain. |

**Picked: C, implemented as a LangGraph agent.** The candidate chose this ("make tools and make model use them if it is needed"). Supporting rationale for the walkthrough: *"The LLM handles language; code handles facts."*

## 5. Design

### 5.1 Stack
Python 3.12, FastAPI + Uvicorn, SQLite via the stdlib `sqlite3` (opened **read-only** at query time), Pydantic v2, pytest, and **LangGraph** with `langchain-openai` (`ChatOpenAI` pointed at a configurable base URL). Dependencies go in a `pyproject.toml` with a venv. The candidate decided on LangGraph (they've used it before) and on OpenAI as the default provider. The rest is the builder's call.

### 5.1a Architecture: light hexagonal (candidate's decision)
- **domain/**: Pydantic schemas (records, citations, response), the **citation verifier**, and the query/tool logic expressed against the repository port. Plain Python, with no FastAPI, LangGraph or OpenAI imports.
- **ports/**: `CaseRepository` (data access) and `AnswerEngine` (`answer(question, history) -> Response`). Only the interfaces we really swap.
- **adapters/**: `SqliteCaseRepository`, a `LangGraphAnswerEngine` (the graph, LLM binding and tool wrappers), and a FastAPI HTTP adapter plus the static UI.
- **Composition root:** a small `app.py`/`container.py` that wires the adapters from env config.
- **Rule:** keep folders few and don't add an interface unless there's a second implementation (real or test fake). The walkthrough line is: *"Grounding rules live in the domain; LangGraph is a replaceable adapter."*

**Graph shape:** `agent` (LLM with tools bound) → conditional edge → `tools` (executes domain tools, appends returned records to state) → back to `agent`. When the model calls `submit_answer` → `verify` (calls the domain verifier; it hydrates items and returns the final response or a safe rejection) → END. State holds messages, the trace, the returned-record index and an iteration count. The iteration cap is enforced by a conditional edge and the recursion limit.

### 5.2 Data model (fictional, hand-written seed)
Tables:
- `staff(id, name, role)`: ~6 staff
- `programs(id, name, description)`: 3 programs (e.g. Housing Support, Employment Readiness, Youth Mentoring)
- `clients(id, first_name, last_name, date_of_birth, enrolled_on)`: ~15 clients
- `cases(id, client_id, program_id, assigned_staff_id, status, opened_on, closed_on)`. Status is one of `open`, `on_hold`, `closed`, `referred_out`.
- `case_status_history(id, case_id, status, changed_on, changed_by_staff_id)`
- `service_activities(id, case_id, staff_id, activity_type, activity_date, duration_minutes)`. Types: `intake`, `check_in`, `home_visit`, `referral`, `workshop`.
- `notes(id, case_id, author_staff_id, created_on, body)`

The seed is a version-controlled Python/JSON file loaded by a `make seed` or `python -m bloompath.seed` command. It deliberately includes:
- **Two clients sharing a first name** (e.g. two "Maria"s), so name-based ambiguity is real
- Cases with no activity in the last 30 days (a natural "who needs follow-up" question)
- Notes with searchable themes (e.g. "transportation", "missed appointment")

A **fixed reference date** (`BLOOMPATH_TODAY`, default `2026-11-30`) is used to resolve "last month", "recent" and so on. This keeps tests and demos reproducible.

### 5.3 Tools (read-only, typed, deterministic)
Each tool validates its inputs with Pydantic, runs parameterized queries, and returns rows in which **every row carries its `table` and `id`**. Results are capped at a maximum row count, and the response states when results were truncated. The planned set is small (5–7):

1. `lookup_entities(kind: client|staff|program, name)`: fuzzy name lookup. Returns *all* matches, so the model can see when a name is ambiguous.
2. `find_cases(status?, staff_id?, program_id?, client_id?, opened_from?, opened_to?)`
3. `get_case_detail(case_id)`: the case with its status history, activities and notes
4. `list_activities(client_id?, case_id?, staff_id?, program_id?, activity_type?, date_from?, date_to?)`
5. `count_cases(group_by: status|staff|program|none, filters…)`: **aggregation in code**
6. `search_notes(keywords[], client_id?, case_id?, date_from?, date_to?)`: keyword match. Returns note IDs and snippets.
7. *(optional)* `cases_without_recent_activity(days)`

### 5.4 The answer loop
`POST /api/ask` takes `{ question, history? }`. History is sent by the client so a clarification can be answered on the next turn. The server stays stateless.

1. The system prompt describes the data scope, the rules ("only use tool results; cite every record; ask if ambiguous; refuse if the data can't support it"), and the reference date.
2. The LangGraph agent loop runs, capped at N iterations (e.g. 6). Every tool call and its returned record IDs are recorded in a **trace**.
3. The model finishes by calling a forced `submit_answer` tool whose schema *is* the response shape (§5.5).
4. **Verification (code, not the model):**
   - Every cited `(table, id)` must appear in the trace's returned records. If any don't, the answer is rejected and the response becomes a safe error/refusal, not a guess.
   - An `answered` response must have at least 1 citation.
   - Cited fields must exist on that table.
5. The server returns the structured response plus the trace, which is useful for the demo and for audit.

**Citations for counts and empty results (builder's call).** A citation is either a **record** `{table, id, fields}` or a **query** `{trace_step, tool, args}`. Counts and "none found" answers cite the query step that produced them. A count also cites the underlying case IDs when there are fewer than the row cap. An `answered` response needs at least one citation of either kind.

**Facts come from code, not the model's wording (builder's call).** The model only lists the record IDs that back its answer. The server **hydrates `items` from those IDs** using the trace's returned rows, so the structured data can never be misstated. Any integer the model writes in `answer` must also appear in the cited tool results (for example a `count_cases` total or a row count). If it doesn't, the answer is rejected. This is a cheap heuristic, and the README lists it as a known limit, since prose can still paraphrase wrongly in ways a number check won't catch.

**History (revised 2026-12-04, candidate's decision: server-side threads).** Conversations are kept server-side per `thread_id` by a LangGraph checkpointer, injected into the engine (`InMemorySaver` by default; a persistent saver for production). The client sends `{question, thread_id?}`. Each turn still verifies only against its own tool results (`start_turn` resets them), and numbers are trusted only from the latest question.

~~**History (builder's call).** `history` is text-only `{role, content}` turns. The trace and the set of allowed IDs start empty each turn, so a reply to a clarification ("Maria Lopez, client 3") calls tools again. The server never trusts records the client sends back.~~

Tests drive the graph with a scripted fake chat model (a LangChain fake/stub that emits predefined tool calls), so the graph, the verification and the error paths are tested without network access. Domain and verifier tests don't touch LangGraph at all.

### 5.5 Response schema
```json
{
  "status": "answered | needs_clarification | refused | general",
  "answer": "short natural-language answer",
  "items": [ { "...": "optional structured rows backing the answer" } ],
  "citations": [ { "table": "cases", "id": 12, "fields": ["status", "assigned_staff_id"] } ],
  "clarification": { "question": "...", "options": [ { "label": "Maria Lopez (client 3)", "id": 3 } ] },
  "refusal_reason": "...",
  "trace": [ { "tool": "find_cases", "args": {}, "returned_ids": ["cases:12"] } ]
}
```

### 5.6 Required behaviours, concretely
**Question types (≥3):**
- Caseload and status: "How many open cases does Sara have?" / "Break down cases by status for Housing Support."
- Client history: "What services did Daniel Kim receive in October?"
- Notes search: "Which clients have notes mentioning transportation problems?"
- Follow-up risk: "Which open cases have had no activity in the last 30 days?"

**Ambiguous:** "What's the status of Maria's case?" → two Marias → `needs_clarification` with both as options. "Recent" without a window → use a stated default (30 days) and **say so in the answer**, rather than asking. (This is the builder's call and is documented as an assumption.)

**General (non-data) messages:** greetings, "what can you do?", "what data do you have?". The agent replies with no tool calls and `status: general`. The verifier requires that a `general` reply has **no citations** and mentions no client/staff/program name or record ID from the database. If it does, the reply is rejected. There's no separate router node before the agent. The agent's own tool-call decision is the conditional edge, so a data question can't skip the tools by being misrouted.

**Refusals:** questions outside the data or requiring judgment/prediction. Examples:
- "Will Maria relapse?"
- "Which staff member is the worst performer?"
- "What's Daniel's income/diagnosis?" (not in the schema)
- Anything asking to modify data

### 5.7 UI
One static HTML/JS page served by FastAPI at `/`. It's a chat box that renders each response with a status badge, the answer, a citations table, a clickable clarification option, and a collapsible trace. There's no build step.

### 5.8 Testing
- **Unit:** each tool against the seed DB (filters, date ranges, ambiguity returns multiple matches, caps).
- **Verification:** fabricated citation → rejected; `answered` with no citations → rejected; unknown field → rejected.
- **Loop (fake LLM):** happy path, clarification path, refusal path, iteration cap, malformed tool args, API error → clean error response.
- **API:** FastAPI TestClient for `/api/ask` request/response shape and input validation (length limit, empty question).
- **Live evaluation (opt-in, needs key):** `python -m bloompath.eval` runs ~15 labelled questions against the real model and reports pass/fail on expected status and expected cited IDs. This is how the LLM layer is validated, separately from the unit tests.

### 5.9 Production-readiness touches (kept small)
These are config via env vars, a read-only DB connection, parameterized queries only, typed inputs/outputs, structured logging of each request's trace, timeouts and an iteration cap on the LLM, and graceful errors when the API key is missing or the API fails. There's also a Dockerfile *only if time allows*. The README's "before production" section covers PII sent to the LLM provider, authz and tenant scoping, eval in CI, and observability.

### 5.10 Deliverables
- `README.md`: run instructions, architecture diagram (text), assumptions, tradeoffs, limitations, next steps
- `docs/ai-usage.md`: a running log the candidate keeps. It records which AI tools were used, what for, what was rejected or changed, how the work was verified, and where human judgment mattered most. It's updated as we go, not reconstructed at the end.
- The walkthrough video is recorded by the candidate. A talking-points outline is optional.

## 5.11 Priority order (if time runs short, cut from the bottom)
1. Seed data and the repository/tools
2. LangGraph engine and the citation verifier
3. Tests
4. README
5. Chat UI
6. Live eval script

## 5.12 How AI use is recorded (candidate's decision)
At the end of each milestone the AI assistant pauses and appends a short factual entry to `docs/ai-usage.md`: what it generated, and what it changed or rejected and why. The candidate reviews the code, pushes back where they disagree, and writes their own decisions and rejections in their own words. Early entries already exist: the candidate steered the design from "chatbot querying the DB" to tool calling, and chose the provider and LangGraph.

## 6. Left to the builder
- Exact file and module layout, and naming
- Exact seed contents beyond the deliberate cases in §5.2
- Prompt wording
- UI styling
- Whether `cases_without_recent_activity` is its own tool or a parameter of `find_cases`
