# AI usage log

This is a running record of how AI was used to build this exercise. Entries tagged **[AI]** are factual notes the assistant wrote at the end of each milestone. Entries tagged **[Me]** are my own decisions and judgments, written by me.

## Tools used
- **Claude Code (Claude Opus)** in the terminal, for design discussion, writing the spec and plan, and implementing each task test-first.
- **OpenAI API** (`gpt-4o-mini` by default) is the LLM *inside* the product, used only for choosing tools and wording answers.
- *(add any others)*

## Log

### 2026-12-03: Design
- **[AI]** Proposed three ways to build it: rules only, LLM + tools, and text-to-SQL/RAG. It recommended LLM + tools with code-verified citations.
- **[AI]** Suggested Anthropic Claude as the in-product LLM. Switched to OpenAI after I pointed out that I had OpenAI credit.
- **[AI]** Suggested a plain Python loop instead of LangGraph, on the reasoning that a framework you can't explain hurts. Switched to LangGraph after I confirmed I've used it before.
- **[AI]** Ran an independent "builder check" reviewer on the spec. It raised five gaps: citing counts and empty results, checking numbers in prose, history trust, scope cuts, and who writes this log. The assistant settled the first three and asked me about the last two.
- **[Me]** *(write in your words)* I moved the idea from "a chatbot that queries the DB" to "the model calls tools we wrote". I chose OpenAI, LangGraph and hexagonal architecture. I asked for a conditional edge so general questions skip tools, and accepted doing it as a `general` status on a single agent node instead of a separate router. I chose LangGraph Studio plus Swagger for the demo, and made the chat UI optional.

### 2026-12-04: Task 1, scaffold and config
- **[AI]** Generated `pyproject.toml`, `.env.example` and `Settings.from_env`, test-first (3 tests).
- **[AI]** Added one behaviour the plan didn't list: a blank `LLM_API_KEY` (whitespace only) counts as "not set", so the app reports "LLM not configured" instead of failing on an auth error.

### 2026-12-04: Restructure to match my production layout
- **[AI]** Reviewed the folder structure of my production project (`product-bridge`) at my request. It proposed mirroring its layers: `domain/`, `ports/`, `application/`, `adapters/<system>/`, `api/`, `infra/`, and a composition root.
- **[AI]** Pointed out things *not* to copy: Pydantic v1 `class Config`, `extra="forbid"`, the `parent.parent.parent` env path, settings read at import time, endpoints importing repositories directly, and PascalCase module names.
- **[AI]** Rewrote config test-first (7 tests) as `infra/config.py` on `pydantic-settings`. The API key is a `SecretStr` (the test checks it never appears in `repr`), `.env` is loaded, unknown keys are ignored, ints are bounded, and `get_settings()` is cached.
- **[Me]** *(your words)* I asked for an `infra/config.py` like my production project, because the first version stored the API key as a plain string and didn't load `.env`.

## Rejected / changed suggestions
- AI's first config (stdlib dataclass, plain-string key) → replaced at my request with pydantic-settings + `SecretStr` in `infra/`.
- AI-suggested Anthropic SDK → changed to OpenAI-compatible client (my call: existing credit; still provider-swappable).
- AI-suggested plain loop → LangGraph (my call: familiarity, plus Studio for explainability).
- AI-suggested separate router node? **Rejected by AI itself when I proposed it**, with the reasoning that a misrouted data question would be answered without tools. We kept the agent's own conditional edge.
- *(add your own as you review code)*

## How I verified
- Every task is test-first. I watched each test fail before the code existed, then pass.
- *(add: what you read and checked by hand, eval results, Studio runs)*

## Where human judgment mattered most
- *(your words)*
