"""Read-only SQLite access for an uploaded dataset."""
from __future__ import annotations

import sqlite3
import time
from threading import RLock

import pandas as pd

from config import settings
from .base import Tool

TABLE_NAME = "dataset"

# The authorizer blocks direct writes and writes hidden behind CTEs.
_WRITE_ACTIONS = {
    sqlite3.SQLITE_INSERT, sqlite3.SQLITE_UPDATE, sqlite3.SQLITE_DELETE,
    sqlite3.SQLITE_CREATE_INDEX, sqlite3.SQLITE_CREATE_TABLE,
    sqlite3.SQLITE_CREATE_TEMP_INDEX, sqlite3.SQLITE_CREATE_TEMP_TABLE,
    sqlite3.SQLITE_CREATE_TEMP_TRIGGER, sqlite3.SQLITE_CREATE_TEMP_VIEW,
    sqlite3.SQLITE_CREATE_TRIGGER, sqlite3.SQLITE_CREATE_VIEW,
    sqlite3.SQLITE_DROP_INDEX, sqlite3.SQLITE_DROP_TABLE,
    sqlite3.SQLITE_DROP_TEMP_INDEX, sqlite3.SQLITE_DROP_TEMP_TABLE,
    sqlite3.SQLITE_DROP_TEMP_TRIGGER, sqlite3.SQLITE_DROP_TEMP_VIEW,
    sqlite3.SQLITE_DROP_TRIGGER, sqlite3.SQLITE_DROP_VIEW,
    sqlite3.SQLITE_ALTER_TABLE, sqlite3.SQLITE_REINDEX, sqlite3.SQLITE_ANALYZE,
    sqlite3.SQLITE_ATTACH, sqlite3.SQLITE_DETACH, sqlite3.SQLITE_TRANSACTION,
    sqlite3.SQLITE_SAVEPOINT,
}


def _read_only_authorizer(action: int, arg1: str | None, arg2: str | None, _db: str | None, _source: str | None) -> int:
    """Deny mutations, including mutations hidden behind a CTE."""
    if action in _WRITE_ACTIONS:
        return sqlite3.SQLITE_DENY
    # This function can execute arbitrary native code when extensions are enabled.
    if action == sqlite3.SQLITE_FUNCTION and (arg2 or arg1 or "").lower() == "load_extension":
        return sqlite3.SQLITE_DENY
    return sqlite3.SQLITE_OK


class Dataset:
    """Wraps one uploaded CSV/XLSX file as an in-memory SQL table."""

    def __init__(self, df: pd.DataFrame):
        self.df = df
        # Analyst nodes may run on worker threads; access is serialized.
        self.conn = sqlite3.connect(":memory:", check_same_thread=False)
        self._lock = RLock()
        df.to_sql(TABLE_NAME, self.conn, index=False, if_exists="replace")
        self.conn.execute("PRAGMA query_only = ON")
        self.conn.set_authorizer(_read_only_authorizer)

    @classmethod
    def from_file(cls, path: str) -> "Dataset":
        if path.lower().endswith((".xlsx", ".xls")):
            df = pd.read_excel(path)
        else:
            df = pd.read_csv(path)
        df.columns = [str(c).strip().replace(" ", "_") for c in df.columns]
        return cls(df)

    def schema_description(self) -> str:
        with self._lock:
            cur = self.conn.execute(f"PRAGMA table_info({TABLE_NAME})")
            cols = [f"- {row[1]} ({row[2]})" for row in cur.fetchall()]
        return f"Table `{TABLE_NAME}` ({len(self.df)} rows):\n" + "\n".join(cols)

    def preview(self, n: int = 5) -> str:
        return self.df.head(n).to_markdown(index=False)

    def run_sql(self, query: str) -> str:
        deadline = time.monotonic() + settings.sql_timeout_seconds

        def _stop_long_query() -> int:
            return int(time.monotonic() >= deadline)

        try:
            with self._lock:
                self.conn.set_progress_handler(_stop_long_query, 10_000)
                try:
                    result = pd.read_sql_query(query, self.conn)
                finally:
                    self.conn.set_progress_handler(None, 0)
        except Exception as exc:  # noqa: BLE001 - surfaced back to the LLM, not raised
            return f"SQL ERROR: {exc}"
        if result.empty:
            return "Query returned no rows."
        if len(result) > 30:
            return result.head(30).to_markdown(index=False) + f"\n... ({len(result)} rows total, truncated)"
        return result.to_markdown(index=False)


class SqlTool(Tool):
    name = "run_sql"
    description = (
        "Run a read-only SQL SELECT query against the uploaded dataset "
        f"(table name: `{TABLE_NAME}`). Use it to compute aggregates, "
        "filter, group, or sort the data before drawing conclusions -- "
        "don't guess numbers, query for them."
    )
    input_schema = {
        "type": "object",
        "properties": {
            "query": {"type": "string", "description": "A single SQL SELECT statement."}
        },
        "required": ["query"],
    }

    def __init__(self, dataset: Dataset):
        self._dataset = dataset
        self._history: list[str] = []
        self._history_lock = RLock()

    @property
    def history(self) -> list[str]:
        with self._history_lock:
            return list(self._history)

    def run(self, query: str) -> str:
        q = query.strip().rstrip(";")
        if len(q) > settings.max_sql_query_chars:
            return f"Query exceeds the {settings.max_sql_query_chars:,}-character limit."
        if not q.lower().startswith(("select", "with")):
            return "Only read-only SELECT statements are allowed."
        with self._history_lock:
            self._history.append(q)
        return self._dataset.run_sql(q)


class DatasetProfileTool(Tool):
    """Give agents a compact, numbers-backed first look at any dataset."""

    name = "get_dataset_profile"
    description = (
        "Return a compact profile of the uploaded dataset: row count, column "
        "types, missing values, cardinality, and numeric ranges. Use this "
        "before SQL to choose focused follow-up queries."
    )
    input_schema = {"type": "object", "properties": {}}

    def __init__(self, dataset: Dataset):
        self._dataset = dataset

    def run(self) -> str:
        df = self._dataset.df
        lines = [f"Dataset profile: {len(df):,} rows × {len(df.columns):,} columns"]
        for column in df.columns[:50]:
            series = df[column]
            details = [f"dtype={series.dtype}", f"missing={int(series.isna().sum()):,}"]
            details.append(f"unique={int(series.nunique(dropna=True)):,}")
            if pd.api.types.is_numeric_dtype(series) and series.notna().any():
                details.append(f"min={series.min():g}")
                details.append(f"max={series.max():g}")
            lines.append(f"- {column}: " + ", ".join(details))
        if len(df.columns) > 50:
            lines.append(f"... ({len(df.columns) - 50} additional columns omitted)")
        return "\n".join(lines)
