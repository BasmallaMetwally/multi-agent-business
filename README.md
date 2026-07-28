# 📊 Multi-Agent Business Consultant

[![Tests](https://img.shields.io/badge/tests-60%20passing-brightgreen)](#testing)
[![Python](https://img.shields.io/badge/python-3.11%20%7C%203.12-blue)](#quickstart)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)
[![Docker](https://img.shields.io/badge/docker-ready-2496ED?logo=docker&logoColor=white)](#docker-fastest-path-no-local-python-needed)
<!-- Once this is pushed to your own GitHub repo, you can swap the line
above for a live CI badge:
[![Tests](https://github.com/<you>/<repo>/actions/workflows/tests.yml/badge.svg)](https://github.com/<you>/<repo>/actions/workflows/tests.yml) -->

Four specialized agents — **Data Analyst**, **Financial Analyst**, **Marketing
Analyst**, **Report Writer** — analyze an uploaded dataset (and optionally a
report) **in parallel**, *discuss* their findings with each other, and produce
one prioritized recommendations report as both Markdown and a polished HTML
workpaper.

Runs with **zero setup** in offline demo mode, or with real **Claude**
analysis once you add an API key. 60 automated tests, a Docker image, and a
CI workflow are included — this is built like production software, not a
notebook.

```bash
docker compose up --build
# → http://localhost:8501, demo mode, no API key needed
```

## Screenshots

| Interactive dashboard (auto-charted from your dataset) | Standalone HTML workpaper |
|---|---|
| ![Dashboard tab showing KPI cards and three auto-generated Plotly charts](assets/screenshots/dashboard.png) | ![Polished HTML report with executive summary and prioritized recommendations](assets/screenshots/html_report.png) |

| Final report tab, with per-agent findings and downloads |
|---|
| ![Final report tab with executive summary, recommendations, and download buttons](assets/screenshots/final_report_tab.png) |

## Why this isn't just a prompt chain

Most "multi-agent" demos are a fixed sequence of prompts: A runs, then B,
then C, done. This project has two genuinely agentic properties on top of
that:

**1. The three analysts run concurrently, not in sequence.** LangGraph
fans out from `START` to all three analyst nodes at once — they don't wait
on each other or see each other's findings before forming their own view.
This isn't just a speed optimization: feeding Analyst B the output of
Analyst A invites anchoring bias, where B just agrees with whoever went
first. Independent analysis, reconciled once and deliberately in
Discussion, produces more honest disagreement.

**2. Discussion can send exactly one analyst back for a second look.**
After the three independent passes, a Discussion step reconciles them and
can flag that a specific open question is worth another round — bounded to
`MAX_DISCUSSION_ROUNDS` (default 1) so it can't loop forever:

```
                    ┌──► Data Analyst ───────┐
                    │                        │
   START ───────────┼──► Financial Analyst ──┼──► Discussion ──► Report Writer ──► END
                    │                        │        │  ▲
                    └──► Marketing Analyst ──┘         │  │
                                                        │  │
                              (≤ 1 round) one flagged analyst
                              re-runs and reports straight
                              back into Discussion
```

That's a real cycle in the graph — the exact thing LangGraph's `StateGraph`
is for, and something a linear chain (or most "multi-agent" tutorials) can't
express. Run the CLI and you'll see it happen live:

```
✅ Data Analyst finished
✅ Financial Analyst finished
✅ Marketing Analyst finished
💬 Discussion round 1 finished -> requested a follow-up from financial_analyst
✅ Financial Analyst finished          ← the loop, actually executing
💬 Discussion round 2 finished -> no follow-up needed
📄 Report Writer finished
```

The follow-up decision itself is a **forced structured tool call**
(`flag_followup`, called with Anthropic's `tool_choice`), not a regex parsed
out of free-text — see [`agents/discussion.py`](agents/discussion.py).

## How each requested skill shows up in the code

| Skill | Where |
|---|---|
| **Agentic AI** | [`agents/base.py`](agents/base.py) — a ReAct-style loop where the LLM chooses which tool to call, with what arguments, reads the result, and repeats |
| **LangGraph** | [`graph/orchestrator.py`](graph/orchestrator.py) — `StateGraph` with true parallel fan-out/fan-in *and* a bounded cycle (discussion ↔ analyst) |
| **RAG** | [`tools/rag_tool.py`](tools/rag_tool.py) — chunking + TF-IDF retrieval over an uploaded PDF/TXT report |
| **SQL** | [`tools/sql_tool.py`](tools/sql_tool.py) — uploaded CSV/XLSX loaded into SQLite; agents write real `SELECT` queries via a `run_sql` tool, sandboxed to read-only |
| **Data profiling** | [`tools/sql_tool.py`](tools/sql_tool.py) — agents first receive row/column counts, missingness, cardinality, and numeric ranges, then target SQL questions efficiently |
| **LLMs** | [`llm/claude_llm.py`](llm/claude_llm.py) — direct Anthropic Messages API integration (tool use, forced tool choice, token/cost accounting) |

## Quickstart

### Docker (fastest path, no local Python needed)

```bash
docker compose up --build
```

Open `http://localhost:8501` — demo mode is on by default, so it works with
zero configuration. For real Claude analysis: `cp .env.example .env`, fill
in `ANTHROPIC_API_KEY`, then `docker compose up --build` again.

CLI via Docker instead of the UI:
```bash
docker compose run --rm app python main.py --data data/sample_sales.csv --demo
```

> **On Docker verification:** this project's own dev sandbox has no access
> to container registries (pulling `python:3.12-slim` from Docker Hub
> returns `403 Forbidden` under its network policy), so `docker build`
> itself couldn't be run start-to-finish here. Everything else about the
> Dockerfile *was* verified, though: Docker's daemon was installed and run
> directly in an equivalent Ubuntu 24.04 sandbox, `docker build` parsed the
> Dockerfile correctly (it only failed at the registry pull), and — most
> importantly — every instruction in the Dockerfile after `FROM` (the
> `pip install --no-cache-dir --require-hashes -r requirements.lock`, the CLI entry point,
> the exact `streamlit run` command with its exact flags, and the exact
> Python one-liner used in `HEALTHCHECK`) was run for real in a from-scratch
> virtualenv with *only* `requirements.lock` installed — nothing else on the
> system leaking in and masking a missing dependency. All of it passed,
> including the healthcheck returning `ok`. Please still confirm
> `docker compose up --build` on your own machine before relying on it, but
> a registry pull is the only untested step.

### Local Python

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.lock

# Zero setup, no API key:
python main.py --data data/sample_sales.csv --report data/sample_report.txt --demo
```

For real Claude-written analysis: `cp .env.example .env`, set
`ANTHROPIC_API_KEY`, then drop `--demo`. If no key is set, the CLI/UI
automatically fall back to demo mode instead of crashing.

```bash
streamlit run app.py
```
Upload a CSV/XLSX (and optionally a PDF/TXT report) in the sidebar, hit
**Run analysis**, and get: a KPI + Plotly dashboard tab (auto-detected from
whatever columns your dataset has), the final report, each agent's raw
findings, the full run log (showing the discussion loop), and downloads for
both `report.md` and a polished `report.html` workpaper.

Uploads are limited to 25 MB by default and are deleted from the server's
temporary directory immediately after processing. Set `MAX_UPLOAD_MB` in
`.env` to adjust that limit for a trusted deployment.

### Public deployment

For a public Streamlit deployment, enable authentication and use a secure,
private `UPLOAD_DIR`. Generate a PBKDF2 password hash with
`python scripts/generate_password_hash.py`, then configure it outside source
control:

```dotenv
APP_AUTH_REQUIRED=true
APP_USERS_JSON={"analyst":{"password_hash":"<generated hash>","role":"analyst"}}
RATE_LIMIT_REQUESTS=10
RATE_LIMIT_WINDOW_SECONDS=3600
```

Only `analyst` and `admin` roles may start an analysis. Every report includes
the SQL and report searches used as evidence, a deterministic quality score,
and per-agent runtime/token/cost metrics in the UI and structured logs.

For multiple application instances, set `REDIS_URL`; rate limits then use a
shared Redis store. `SENTRY_DSN` enables Sentry error and trace reporting.
For enterprise SSO, place the application behind an OIDC-aware proxy (such as
oauth2-proxy) and configure `SSO_USER_HEADER` and `SSO_ROLE_HEADER`. Only
trust these headers when the proxy strips user-supplied copies.

## Testing

```bash
pip install --require-hashes -r requirements.lock -r requirements-dev.lock
pytest -v
```

**60 tests**, all passing, covering every layer — not just the happy path:

| File | Covers |
|---|---|
| `test_sql_tool.py` | SQL aggregation correctness, blocked write statements, malformed-query handling |
| `test_rag_tool.py` | Chunking/overlap, TF-IDF retrieval relevance, empty-index edge cases |
| `test_mock_llm.py` | Deterministic tool-then-answer flow, forced `flag_followup` behaviour |
| `test_graph_routing.py` | The compiled graph's actual edges match the intended parallel + loop design |
| `test_end_to_end.py` | Full pipeline; **explicitly asserts the follow-up loop fires once and terminates** |
| `test_dashboard_charts.py` | Chart auto-detection across numeric/categorical/datetime columns, edge cases (empty df, single row, no-numeric) |
| `test_html_report.py` | Exhibit/exec-summary rendering, effort-tag styling, and a **regression test** for content silently being dropped |
| `test_cli.py` | `main.py` invoked as a real subprocess — argument parsing, file output, `--no-html` |

Runs fully offline against `MockLLM` — no API key or network access
required, including in CI (`.github/workflows/tests.yml`, matrix-tested on
Python 3.11 and 3.12).

## Project structure

```
config.py                 # tunables + verified Claude pricing table for cost estimates
main.py                   # CLI entry point
app.py                    # Streamlit upload UI + Plotly dashboard
Dockerfile, docker-compose.yml, .dockerignore
LICENSE                    # MIT
CONTRIBUTING.md
.github/
  workflows/tests.yml
  ISSUE_TEMPLATE/, PULL_REQUEST_TEMPLATE.md
llm/
  base.py                 # BaseLLM interface incl. force_tool (tool_choice) + token accounting
  claude_llm.py           # real Anthropic API backend
  mock_llm.py             # deterministic offline backend for --demo
tools/
  sql_tool.py             # CSV/XLSX -> in-memory SQLite + run_sql tool (SELECT-only)
  rag_tool.py             # chunking + TF-IDF retrieval + search_report tool
agents/
  base.py                 # shared tool-calling (ReAct) loop
  data_analyst.py / financial_analyst.py / marketing_analyst.py
  discussion.py           # moderator; follow-up decision via forced flag_followup tool call
  report_writer.py        # final Markdown report synthesis
graph/
  orchestrator.py         # LangGraph StateGraph: parallel fan-out/fan-in + bounded loop
reporting/
  html_report.py          # Markdown -> standalone styled HTML "workpaper"
  dashboard_charts.py     # auto-detecting Plotly figures for the Streamlit dashboard
tests/                    # 60 tests -- see Testing above
data/sample_sales.csv     # synthetic sample dataset (240 rows)
data/sample_report.txt    # synthetic sample report, for the RAG path
examples/                 # real --demo output, both .md and .html, committed for reference
assets/screenshots/       # README images, generated from a real run (see Screenshots above)
```

## Design notes / why these choices

- **Parallel fan-out, not a linear chain.** Verified with a standalone
  LangGraph reproduction before touching the real code (see development
  history) that `StateGraph` genuinely executes independent branches
  concurrently within a superstep, and that a shared field written by
  multiple parallel nodes (`log`) needs an explicit reducer
  (`Annotated[list, operator.add]`) or LangGraph raises — it does not
  silently pick one write. This is exactly the kind of bug you only find by
  running the graph, not by reading about LangGraph.
- **Structured tool calls for control-flow decisions.** The Discussion
  node's follow-up verdict uses `tool_choice={"type":"tool","name":"flag_followup"}`
  instead of asking the model to end its message with a parseable marker.
  Schema-validated beats regex for anything the graph's routing logic
  depends on.
- **Raw Anthropic SDK instead of a LangChain chat model.** LangGraph only
  orchestrates the *graph*; nodes are plain Python functions, so each one
  calls Claude's Messages API directly, keeping the tool-calling protocol
  transparent.
- **SQLite instead of a real DB.** The uploaded file is the only source of
  truth, fresh in-memory per run. `SqlTool` hard-blocks anything that isn't
  a `SELECT`/`WITH` statement.
- **TF-IDF instead of a real embedding model.** Dependency-light and fully
  offline. `ReportIndex.search()` is the only method anything else depends
  on, so swapping in real embeddings (e.g. Voyage AI) plus a real vector
  store (Chroma, pgvector, Pinecone) only touches `tools/rag_tool.py`.
- **A mock LLM, not a shortened demo.** `--demo` mode still runs every tool
  for real against real uploaded data, and the mock's report-writer path
  produces genuinely structured Markdown (see `MockLLM._synthesize_report`)
  so the HTML workpaper renderer is exercised for real too — not just the
  analysis prose.
- **A pandas 3.0 lesson, left in as a regression test.** While building the
  chart auto-detection, categorical columns silently stopped being
  detected. Cause: pandas 3.x gives strings a dedicated `str` dtype that is
  **not** `object` anymore, so a `df[c].dtype == object` check — extremely
  common, previously-correct code — now silently matches nothing. Fixed
  with `pd.api.types.is_string_dtype(df[c])`, which is correct on both
  pandas 2.x and 3.x, and kept as `test_pandas_3_string_dtype_is_detected_as_categorical`
  so it can't regress silently again.

## Porting to CrewAI

The same four roles map onto CrewAI's `Agent` / `Task` / `Crew` primitives
if you'd rather use its higher-level abstraction instead of LangGraph's
explicit graph:

```python
from crewai import Agent, Task, Crew, Process

data_analyst = Agent(role="Data Analyst", goal="...", tools=[sql_tool])
financial_analyst = Agent(role="Financial Analyst", goal="...", tools=[sql_tool])
marketing_analyst = Agent(role="Marketing Analyst", goal="...", tools=[sql_tool, rag_tool])
report_writer = Agent(role="Report Writer", goal="...")

crew = Crew(
    agents=[data_analyst, financial_analyst, marketing_analyst, report_writer],
    tasks=[data_task, financial_task, marketing_task, report_task],
    process=Process.hierarchical,  # closest CrewAI equivalent of a moderated discussion
    manager_llm="claude-sonnet-5",
)
crew.kickoff()
```

LangGraph was used as the primary implementation because true parallel
fan-out plus a bounded "send one analyst back" cycle needs an explicit state
machine with conditional edges, which LangGraph exposes directly. CrewAI's
`Process.hierarchical` approximates the discussion/follow-up part via a
manager agent delegating re-work, but doesn't give the same explicit control
over concurrency or exactly when the loop terminates.

## Extending this

- **Real vector DB / embeddings** — replace `ReportIndex` in `tools/rag_tool.py`.
- **More agents** — add a module under `agents/`, add a node + edges in
  `graph/orchestrator.py` (remember the `Annotated[..., operator.add]`
  reducer for any state field a new parallel node writes to).
- **Let Discussion flag more than one analyst per round** — currently
  `flag_followup` picks a single `followup_agent`; widening the schema to a
  list and fanning back out to multiple nodes at once is a natural next
  step now that the graph is already parallel.
- **Evaluation** — `AgentResult.transcript` (returned by `run_tool_agent`)
  has the full tool-call history; log it to build a golden-dataset eval for
  prompt/tool changes.
- **Persistence/auth/multi-tenant cost tracking** — out of scope for a demo;
  `ClaudeLLM.cost_estimate_usd()` gives you the per-run number to build on.

## Limitations

- Demo mode's "analysis" is templated, not real reasoning — it exists to
  prove the pipeline (including the HTML/dashboard rendering paths) works,
  not to replace Claude.
- TF-IDF retrieval is bag-of-words; it won't catch semantic matches that
  don't share vocabulary. Fine for a single short report, not a large
  document corpus.
- The discussion loop sends back **one** agent per round by design (bounded
  cost/latency, easy to follow) — raise `MAX_DISCUSSION_ROUNDS` in `.env`
  for more back-and-forth.
- The Docker image's base-layer pull (`FROM python:3.12-slim`) is the one
  step not verified end-to-end in this repo's own dev sandbox, due to that
  sandbox's network policy blocking container registries — see the note
  under [Quickstart](#quickstart). Every instruction *after* `FROM` was
  independently verified.

## Contributing

Contributions are welcome — see [`CONTRIBUTING.md`](CONTRIBUTING.md) for
how to get set up, what to test before opening a PR, and a table of where
in the codebase common changes belong. No API key is required to develop
or test this project.

## License

[MIT](LICENSE) — use this for learning, adapt it for your own consulting
workflows, or fork it into something else entirely.

## Acknowledgments

Built with [LangGraph](https://github.com/langchain-ai/langgraph),
[Claude](https://www.anthropic.com/claude), [Streamlit](https://streamlit.io/),
[Plotly](https://plotly.com/python/), and [pandas](https://pandas.pydata.org/).
If this project helped you learn something about agentic workflows, a ⭐
on the repo is always appreciated.
