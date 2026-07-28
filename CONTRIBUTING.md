# Contributing

Thanks for considering a contribution. This project is intentionally small
and readable — please help keep it that way.

## Getting set up

```bash
git clone https://github.com/<your-username>/multi-agent-business-consultant.git
cd multi-agent-business-consultant
python3 -m venv .venv && source .venv/bin/activate
pip install --require-hashes -r requirements.lock -r requirements-dev.lock
pytest -v          # 60 tests, all offline, no API key needed
python main.py --data data/sample_sales.csv --report data/sample_report.txt --demo
```

If all of that passes, you're ready to go. You do **not** need an
`ANTHROPIC_API_KEY` to develop, test, or review this project — everything
above runs against the offline `MockLLM` (see `llm/mock_llm.py`).

## Before opening a PR

1. **Add or update tests.** Every module under `agents/`, `tools/`,
   `graph/`, and `reporting/` has a matching file in `tests/`. If you change
   behavior, a test should change with it. `test_end_to_end.py` in
   particular asserts on the discussion follow-up loop by name — if you
   touch `graph/orchestrator.py` or `agents/discussion.py`, re-read it
   first.
2. **Run the full suite**: `pytest -v`. CI (`.github/workflows/tests.yml`)
   runs the same command on Python 3.11 and 3.12 — if it fails locally, it
   will fail there too.
3. **Keep functions framework-agnostic where the project already is.**
   `llm/base.py` defines `BaseLLM` specifically so `ClaudeLLM` and
   `MockLLM` stay interchangeable everywhere else in the codebase. New LLM
   backends (a different provider, a different Claude model wrapper)
   should implement that same interface rather than being special-cased
   into `agents/` or `graph/`.
4. **Match the existing style**: type hints on function signatures,
   docstrings that explain *why* a design choice was made (not just what
   the code does), and small, single-purpose modules over large ones.

## Where to look before adding something new

| You want to... | Start here |
|---|---|
| Add a new agent (e.g. an Operations Analyst) | `agents/` for the module, `graph/orchestrator.py` for the node + edges |
| Change what the discussion loop can do | `agents/discussion.py` (the `flag_followup` tool schema) |
| Swap TF-IDF for real embeddings | `tools/rag_tool.py` — `ReportIndex.search()` is the only method anything else calls |
| Add a chart to the dashboard | `reporting/dashboard_charts.py` — return `None` when the dataset shape doesn't support it, never raise |
| Change the HTML report's design | `reporting/html_report.py` |
| Add a CLI flag | `main.py` |

## Reporting bugs

Open an issue with: what you ran (exact command), what you expected, what
happened instead, and — if it's not obvious from the traceback — your
Python version and OS. If it's reproducible with `--demo` mode, a
before/after of `outputs/report.md` or a snippet of the terminal log
(`✅ Data Analyst finished`, etc.) is more useful than a description.

## Ideas for contributions

See the **Extending this** section in `README.md` for concrete starting
points (real vector DB, letting Discussion flag multiple analysts at once,
evaluation harnesses, etc.) — those are genuine gaps, not filler.

## Code of conduct

Be respectful, assume good faith, and keep discussion focused on the code.
