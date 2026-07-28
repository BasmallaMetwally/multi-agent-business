import pandas as pd

from reporting.html_report import render_html_report


STRUCTURED_REPORT = """# Executive Summary
This business is performing well overall, with strong online growth.

## Data Overview
The dataset has 240 rows covering four regions.

## Financial Analysis
Margins are healthy in Beauty but thin in Electronics.

## Recommendations
1. **Protect Electronics margin by avoiding discount wars** -- rationale: competitors are racing to the bottom. (Effort: Low)
2. **Invest in a retention program for returning customers** -- rationale: they are more profitable per order. (Effort: Medium)
3. **Overhaul the fulfillment pipeline for online orders** -- rationale: needed for scale. (Effort: High)
"""

UNSTRUCTURED_REPORT = "Just some plain prose with no headers at all, as a fallback case."


def test_structured_report_produces_exhibits_and_exec_summary():
    html = render_html_report(STRUCTURED_REPORT, "test.csv", None, "Test mode")
    assert "Executive Summary" in html
    assert "strong online growth" in html
    assert 'class="exhibit"' in html
    assert "Protect Electronics margin" in html


def test_recommendations_get_effort_tags_and_no_raw_marker_text():
    html = render_html_report(STRUCTURED_REPORT, "test.csv", None, "Test mode")
    assert 'class="eff-tag eff-low"' in html
    assert 'class="eff-tag eff-med"' in html
    assert 'class="eff-tag eff-high"' in html
    # the raw "(Effort: Low)" marker text should be stripped out, not
    # duplicated alongside the styled tag
    assert "(Effort: Low)" not in html
    assert "(Effort: Medium)" not in html


def test_unstructured_report_content_is_not_silently_dropped():
    """Regression test: content must always render even if the model
    output doesn't follow the requested H1/H2 markdown structure."""
    html = render_html_report(UNSTRUCTURED_REPORT, "test.csv", None, "Test mode")
    assert "Just some plain prose" in html


def test_chart_appears_when_dataset_has_numeric_and_categorical_columns():
    df = pd.DataFrame({"region": ["Cairo", "Giza", "Cairo"], "revenue": [10, 20, 15]})
    html = render_html_report(STRUCTURED_REPORT, "test.csv", df, "Test mode")
    assert 'class="chart-wrap"' in html
    assert "<svg" in html


def test_no_chart_when_dataset_is_none():
    html = render_html_report(STRUCTURED_REPORT, "test.csv", None, "Test mode")
    assert 'class="chart-wrap"' not in html


def test_usage_line_appears_in_footer():
    html = render_html_report(STRUCTURED_REPORT, "test.csv", None, "Test mode", usage_line="1,234 tokens \u00b7 $0.01")
    assert "1,234 tokens" in html


def test_html_is_well_formed_document():
    html = render_html_report(STRUCTURED_REPORT, "test.csv", None, "Test mode")
    assert html.strip().startswith("<!DOCTYPE html>")
    assert html.strip().endswith("</html>")
    assert "<title>" in html


def test_html_escapes_raw_markdown_and_dynamic_values():
    html = render_html_report(
        "# Summary\n<script>alert('xss')</script>\n\n## Recommendations\n1. Keep it safe.",
        dataset_name='sales\"><script>alert(1)</script>',
        dataset_df=None,
        mode_label="<img src=x onerror=alert(1)>",
        usage_line="<b>unsafe</b>",
    )
    assert "<script>" not in html
    assert "<img src=x" not in html
    assert "&lt;script&gt;" in html
