"""
Auto-detecting chart builders for the Streamlit dashboard.

Kept separate from app.py (which can't be imported/tested outside a
running Streamlit session) so this logic is unit-testable in isolation --
see tests/test_dashboard_charts.py. Each function returns a plotly
Figure or None (never raises), so app.py can render whatever comes back
without special-casing "this dataset doesn't have that shape of data".

Column-type detection uses pandas.api.types (is_numeric_dtype /
is_string_dtype / is_datetime64_any_dtype) rather than comparing against
`object` directly -- pandas 3.x introduced a dedicated string dtype that
is NOT `object`, so an `== object` check silently sees zero string
columns on pandas 3.x. This bit us once already during development; see
git history / the module docstring in reporting/html_report.py.
"""
from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

PAPER_BG = "#F2F4F1"
INK = "#1B2430"
ACCENT = "#A63D2F"
MUTED = "#6B7280"
PALETTE = ["#1B2430", "#5C6B73", "#A63D2F", "#2F6E4E", "#8A8578", "#4A5568"]


def _numeric_cols(df: pd.DataFrame) -> list[str]:
    return [c for c in df.columns if pd.api.types.is_numeric_dtype(df[c])]


def _categorical_cols(df: pd.DataFrame, max_unique: int = 15) -> list[str]:
    return [
        c
        for c in df.columns
        if pd.api.types.is_string_dtype(df[c]) and 1 < df[c].nunique() <= max_unique
    ]


def _datetime_col(df: pd.DataFrame) -> str | None:
    for c in df.columns:
        if pd.api.types.is_datetime64_any_dtype(df[c]):
            return c
    # try parsing likely date-named string columns rather than every
    # string column, to avoid false positives on things like "region"
    for c in df.columns:
        if pd.api.types.is_string_dtype(df[c]) and any(
            token in c.lower() for token in ("date", "time", "day", "month", "year")
        ):
            try:
                parsed = pd.to_datetime(df[c], errors="raise")
                if parsed.notna().mean() > 0.9:
                    return c
            except (ValueError, TypeError):
                continue
    return None


def _style(fig: go.Figure, title: str) -> go.Figure:
    fig.update_layout(
        title=dict(text=title, font=dict(family="IBM Plex Sans, sans-serif", size=15, color=INK)),
        paper_bgcolor=PAPER_BG,
        plot_bgcolor=PAPER_BG,
        font=dict(family="IBM Plex Sans, sans-serif", color=INK, size=12),
        margin=dict(l=10, r=10, t=44, b=10),
        colorway=PALETTE,
        legend=dict(bgcolor="rgba(0,0,0,0)"),
    )
    fig.update_xaxes(gridcolor="#DCE0D8", zerolinecolor="#DCE0D8")
    fig.update_yaxes(gridcolor="#DCE0D8", zerolinecolor="#DCE0D8")
    return fig


def kpi_cards(df: pd.DataFrame, max_cards: int = 4) -> list[dict]:
    """Returns [{label, value}] for the top numeric columns, formatted
    for st.metric. Picks sums for count-like/amount-like columns."""
    cards = []
    for col in _numeric_cols(df)[:max_cards]:
        total = df[col].sum()
        label = col.replace("_", " ").title()
        value = f"{total:,.0f}" if abs(total) >= 100 else f"{total:,.2f}"
        cards.append({"label": label, "value": value})
    cards.append({"label": "Rows", "value": f"{len(df):,}"})
    return cards


def top_categories_bar(df: pd.DataFrame) -> go.Figure | None:
    """Sum of the first numeric column, grouped by the first categorical
    column -- the single most generically useful chart for a business
    dataset ('revenue by region', 'units by category', ...)."""
    numeric = _numeric_cols(df)
    categorical = _categorical_cols(df)
    if not numeric or not categorical:
        return None
    value_col, group_col = numeric[0], categorical[0]
    agg = df.groupby(group_col)[value_col].sum().sort_values(ascending=False).head(10).reset_index()
    fig = px.bar(agg, x=group_col, y=value_col, text_auto=".2s")
    fig.update_traces(marker_color=INK)
    return _style(fig, f"{value_col.replace('_', ' ').title()} by {group_col.replace('_', ' ').title()}")


def trend_over_time(df: pd.DataFrame) -> go.Figure | None:
    """Line chart of the first numeric column over time, if a date-like
    column exists. Returns None (not an empty chart) when there isn't one,
    so the caller can skip this section entirely."""
    date_col = _datetime_col(df)
    numeric = _numeric_cols(df)
    if not date_col or not numeric:
        return None
    value_col = numeric[0]
    ts = df.copy()
    ts[date_col] = pd.to_datetime(ts[date_col], errors="coerce")
    ts = ts.dropna(subset=[date_col]).groupby(pd.Grouper(key=date_col, freq="W"))[value_col].sum().reset_index()
    if len(ts) < 2:
        return None
    fig = px.line(ts, x=date_col, y=value_col, markers=True)
    fig.update_traces(line_color=ACCENT, marker_color=INK)
    return _style(fig, f"{value_col.replace('_', ' ').title()} Over Time")


def segment_breakdown_pie(df: pd.DataFrame) -> go.Figure | None:
    """Pie/donut of the SECOND categorical column (if one exists), so it
    doesn't just duplicate the bar chart's grouping."""
    numeric = _numeric_cols(df)
    categorical = _categorical_cols(df)
    if not numeric or len(categorical) < 2:
        return None
    value_col, group_col = numeric[0], categorical[1]
    agg = df.groupby(group_col)[value_col].sum().reset_index()
    fig = px.pie(agg, names=group_col, values=value_col, hole=0.55)
    fig.update_traces(marker=dict(colors=PALETTE))
    return _style(fig, f"{value_col.replace('_', ' ').title()} Share by {group_col.replace('_', ' ').title()}")


def build_dashboard_figures(df: pd.DataFrame) -> dict[str, go.Figure]:
    """Convenience entry point for app.py: returns only the charts that
    actually apply to this dataset's shape (never a dict of Nones)."""
    figures = {
        "Top segments": top_categories_bar(df),
        "Trend": trend_over_time(df),
        "Breakdown": segment_breakdown_pie(df),
    }
    return {name: fig for name, fig in figures.items() if fig is not None}
