"""Render the Markdown report as a standalone HTML document."""
from __future__ import annotations

from html import escape
import re
from datetime import datetime

import markdown as md
import pandas as pd

_EFFORT_RE = re.compile(r"[\(\[]?\s*effort\s*:?\s*(low|medium|med|high)\s*[\)\]]?", re.IGNORECASE)

_CSS = """
:root {
  --ink: #1B2430;
  --paper: #F2F4F1;
  --rule: #CDD3C9;
  --flag: #A63D2F;
  --go: #2F6E4E;
  --muted: #6B7280;
}
* { box-sizing: border-box; }
html, body { margin: 0; padding: 0; }
body {
  background: var(--paper);
  color: var(--ink);
  font-family: 'IBM Plex Sans', Arial, sans-serif;
  line-height: 1.62;
  -webkit-font-smoothing: antialiased;
}
.sheet { max-width: 760px; margin: 0 auto; padding: 56px 32px 100px; }

.masthead { border-bottom: 2px solid var(--ink); padding-bottom: 18px; margin-bottom: 36px; }
.kicker {
  font-family: 'IBM Plex Mono', monospace; font-size: 12px; letter-spacing: 0.12em;
  text-transform: uppercase; color: var(--muted);
}
.masthead h1 {
  font-family: 'IBM Plex Serif', Georgia, serif; font-size: 33px; font-weight: 600;
  margin: 10px 0 6px; letter-spacing: -0.01em;
}
.meta {
  font-family: 'IBM Plex Mono', monospace; font-size: 12.5px; color: var(--muted);
  display: flex; gap: 22px; flex-wrap: wrap; margin-top: 6px;
}
.meta span { white-space: nowrap; }

.exec-summary {
  font-family: 'IBM Plex Serif', Georgia, serif; font-size: 18.5px; line-height: 1.66;
  border-left: 3px solid var(--ink); padding-left: 22px; margin: 8px 0 44px; color: var(--ink);
}
.exec-summary .label {
  display: block; font-family: 'IBM Plex Mono', monospace; font-size: 11px;
  letter-spacing: 0.12em; color: var(--muted); margin-bottom: 10px;
}

section.exhibit { margin: 40px 0; }
.exhibit-label {
  font-family: 'IBM Plex Mono', monospace; font-size: 11.5px; letter-spacing: 0.1em;
  color: var(--muted); border-bottom: 1px solid var(--rule); padding-bottom: 9px;
  margin-bottom: 16px; display: flex; justify-content: space-between; text-transform: uppercase;
}
.exhibit h2 {
  font-family: 'IBM Plex Serif', Georgia, serif; font-size: 21px; font-weight: 600; margin: 0 0 14px;
}
.exhibit p { margin: 0 0 14px; }
.exhibit ul, .exhibit ol { padding-left: 22px; margin: 0 0 14px; }
.exhibit li { margin-bottom: 6px; }
.exhibit strong { font-weight: 600; }

/* Recommendations: ledger rows with an effort tag */
.rec-list { list-style: none; padding: 0; counter-reset: rec; margin: 0; }
.rec-row {
  counter-increment: rec; position: relative; padding: 14px 0 14px 44px;
  border-bottom: 1px solid var(--rule); display: flex; align-items: flex-start; gap: 14px;
}
.rec-row:last-child { border-bottom: none; }
.rec-row::before {
  content: counter(rec, decimal-leading-zero); position: absolute; left: 0; top: 15px;
  font-family: 'IBM Plex Mono', monospace; font-size: 13px; color: var(--muted);
}
.rec-body { flex: 1; }
.eff-tag {
  font-family: 'IBM Plex Mono', monospace; font-size: 10.5px; letter-spacing: 0.08em;
  padding: 2px 7px; border-radius: 3px; white-space: nowrap; margin-left: 10px;
  border: 1px solid currentColor;
}
.eff-low { color: var(--go); }
.eff-med { color: var(--ink); }
.eff-high { color: var(--flag); }

.chart-wrap { margin: 8px 0 44px; }
.chart-wrap .exhibit-label { margin-bottom: 18px; }

.footer {
  margin-top: 56px; padding-top: 16px; border-top: 1px solid var(--rule);
  font-family: 'IBM Plex Mono', monospace; font-size: 11px; color: var(--muted);
  display: flex; justify-content: space-between; flex-wrap: wrap; gap: 8px;
}

@media (max-width: 620px) {
  .sheet { padding: 34px 18px 72px; }
  .masthead h1 { font-size: 24px; }
  .exec-summary { font-size: 16.5px; padding-left: 16px; }
  .meta, .footer { gap: 10px; }
}
@media print {
  body { background: #fff; }
  .rec-row { break-inside: avoid; }
  section.exhibit { break-inside: avoid; }
}
"""

_FONT_LINK = (
    '<link rel="preconnect" href="https://fonts.googleapis.com">'
    '<link href="https://fonts.googleapis.com/css2?family=IBM+Plex+Serif:wght@500;600&'
    "family=IBM+Plex+Sans:wght@400;500;600&family=IBM+Plex+Mono:wght@400;500&display=swap\" "
    'rel="stylesheet">'
)


def _auto_chart(df: pd.DataFrame) -> str:
    """Build a simple SVG bar chart when the dataset supports one."""
    numeric_cols = df.select_dtypes(include="number").columns.tolist()
    categorical_cols = [
        c
        for c in df.columns
        if pd.api.types.is_string_dtype(df[c]) and 1 < df[c].nunique() <= 12
    ]
    if not numeric_cols or not categorical_cols:
        return ""

    value_col, group_col = numeric_cols[0], categorical_cols[0]
    agg = df.groupby(group_col)[value_col].sum().sort_values(ascending=False).head(8)
    if agg.empty:
        return ""

    label_w, chart_w, bar_h, gap = 150, 580, 26, 12
    max_val = float(agg.max()) or 1.0
    rows = []
    for i, (label, val) in enumerate(agg.items()):
        y = 8 + i * (bar_h + gap)
        w = (float(val) / max_val) * (chart_w - label_w - 70)
        rows.append(
            f'<text x="0" y="{y + bar_h / 2 + 4:.0f}" font-family="IBM Plex Mono, monospace" '
            f'font-size="12" fill="#1B2430">{escape(str(label)[:20])}</text>'
            f'<rect x="{label_w}" y="{y}" width="{w:.1f}" height="{bar_h}" fill="#1B2430" rx="1"/>'
            f'<text x="{label_w + w + 10:.1f}" y="{y + bar_h / 2 + 4:.0f}" '
            f'font-family="IBM Plex Mono, monospace" font-size="12" fill="#6B7280">{val:,.0f}</text>'
        )
    height = 16 + len(agg) * (bar_h + gap)
    return f"""
    <div class="chart-wrap">
      <div class="exhibit-label"><span>Exhibit A</span><span>{value_col} by {group_col}</span></div>
      <svg viewBox="0 0 {chart_w} {height}" width="100%" role="img"
           aria-label="{escape(value_col)} by {escape(group_col)}">{''.join(rows)}</svg>
    </div>
    """


def _style_recommendations(section_html: str) -> str:
    def _li(m: re.Match) -> str:
        content = m.group(1)
        effort_match = _EFFORT_RE.search(content)
        eff_class, eff_label = "", ""
        if effort_match:
            level = effort_match.group(1).lower()
            eff_class, eff_label = {
                "low": ("eff-low", "LOW EFFORT"),
                "medium": ("eff-med", "MED EFFORT"),
                "med": ("eff-med", "MED EFFORT"),
                "high": ("eff-high", "HIGH EFFORT"),
            }[level]
            content = _EFFORT_RE.sub("", content)
            content = re.sub(r"[\s\-\u2014,;:]+$", "", content).strip()
        tag = f'<span class="eff-tag {eff_class}">{eff_label}</span>' if eff_label else ""
        return f'<li class="rec-row"><div class="rec-body">{content}{tag}</div></li>'

    section_html = re.sub(r"<li>(.*?)</li>", _li, section_html, flags=re.DOTALL)
    return section_html.replace("<ol>", '<ol class="rec-list">', 1)


def _split_sections(body_html: str) -> tuple[str, list[tuple[str, str]]]:
    """Separate the executive summary from H2 sections."""
    exec_html, rest = "", body_html
    h1 = re.search(r"<h1>(.*?)</h1>(.*?)(?=<h2>|\Z)", body_html, re.DOTALL)
    if h1:
        exec_html = h1.group(2).strip()
        rest = body_html[h1.end():]

    parts = re.split(r"<h2>(.*?)</h2>", rest, flags=re.DOTALL)
    sections = []
    for i in range(1, len(parts), 2):
        heading = parts[i].strip()
        body = parts[i + 1].strip() if i + 1 < len(parts) else ""
        sections.append((heading, body))
    return exec_html, sections


def render_html_report(
    final_report_markdown: str,
    dataset_name: str,
    dataset_df: pd.DataFrame | None,
    mode_label: str,
    usage_line: str | None = None,
) -> str:
    """Convert a Markdown report into a styled HTML workpaper."""
    # Python-Markdown preserves raw HTML by design. Reports can contain
    # model-generated or uploaded content, so render tags as text instead of
    # emitting executable markup in the downloadable workpaper.
    body_html = md.markdown(escape(final_report_markdown), extensions=["extra", "sane_lists"])
    exec_html, sections = _split_sections(body_html)

    # Defensive fallback: if the model's output didn't follow the
    # requested H1/H2 structure (real LLM output is never 100%
    # guaranteed to match instructions), don't silently drop the
    # content -- show it as a single exhibit instead of an empty shell.
    if not exec_html and not sections:
        sections = [("Report", body_html)]

    chart_html = _auto_chart(dataset_df) if dataset_df is not None else ""

    section_blocks = []
    for idx, (heading, section_html) in enumerate(sections, start=1):
        if "recommendation" in heading.lower():
            section_html = _style_recommendations(section_html)
        section_blocks.append(
            f'<section class="exhibit">'
            f'<div class="exhibit-label"><span>Exhibit {idx}</span><span>Business Review</span></div>'
            f"<h2>{heading}</h2>{section_html}"
            f"</section>"
        )

    generated_at = datetime.now().strftime("%b %d, %Y \u00b7 %H:%M")

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(dataset_name)} \u2014 Business Consultant Report</title>
{_FONT_LINK}
<style>{_CSS}</style>
</head>
<body>
<div class="sheet">
  <div class="masthead">
    <span class="kicker">Multi-Agent Business Consultant \u00b7 Confidential Draft</span>
    <h1>{escape(dataset_name)} \u2014 Findings &amp; Recommendations</h1>
    <div class="meta">
      <span>Generated {generated_at}</span>
      <span>{escape(mode_label)}</span>
    </div>
  </div>

  <div class="exec-summary">
    <span class="label">Executive Summary</span>
    {exec_html}
  </div>

  {chart_html}

  {''.join(section_blocks)}

  <div class="footer">
    <span>Data Analyst \u00b7 Financial Analyst \u00b7 Marketing Analyst \u00b7 Report Writer</span>
    <span>{escape(usage_line or '')}</span>
  </div>
</div>
</body>
</html>"""
