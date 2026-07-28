import pandas as pd

from reporting.dashboard_charts import (
    build_dashboard_figures,
    kpi_cards,
    segment_breakdown_pie,
    top_categories_bar,
    trend_over_time,
)


def test_top_categories_bar_uses_first_numeric_and_categorical():
    df = pd.DataFrame(
        {"region": ["Cairo", "Cairo", "Giza"], "category": ["A", "A", "B"], "revenue": [10, 20, 5]}
    )
    fig = top_categories_bar(df)
    assert fig is not None
    assert "region" in fig.layout.title.text.lower()


def test_top_categories_bar_none_without_categorical_column():
    df = pd.DataFrame({"revenue": [10, 20, 5], "cost": [1, 2, 3]})
    assert top_categories_bar(df) is None


def test_top_categories_bar_none_without_numeric_column():
    df = pd.DataFrame({"a": ["x", "y", "z"], "b": ["p", "q", "r"]})
    assert top_categories_bar(df) is None


def test_trend_over_time_detects_date_named_column():
    df = pd.DataFrame(
        {
            "order_date": pd.date_range("2025-01-01", periods=10, freq="D").astype(str),
            "units_sold": range(10),
        }
    )
    fig = trend_over_time(df)
    assert fig is not None


def test_trend_over_time_none_without_date_column():
    df = pd.DataFrame({"region": ["Cairo", "Giza"], "revenue": [10, 20]})
    assert trend_over_time(df) is None


def test_segment_breakdown_pie_needs_two_categorical_columns():
    df_one_cat = pd.DataFrame({"region": ["Cairo", "Giza"], "revenue": [10, 20]})
    assert segment_breakdown_pie(df_one_cat) is None

    df_two_cat = pd.DataFrame(
        {"region": ["Cairo", "Giza"], "channel": ["Online", "Retail"], "revenue": [10, 20]}
    )
    assert segment_breakdown_pie(df_two_cat) is not None


def test_build_dashboard_figures_never_raises_on_empty_df():
    assert build_dashboard_figures(pd.DataFrame()) == {}


def test_build_dashboard_figures_never_raises_on_single_row():
    df = pd.DataFrame({"category": ["A"], "value": [10]})
    # should not raise even though grouping/trend logic has little to work with
    result = build_dashboard_figures(df)
    assert isinstance(result, dict)


def test_kpi_cards_always_includes_row_count():
    df = pd.DataFrame({"a": [1, 2, 3]})
    cards = kpi_cards(df)
    labels = [c["label"] for c in cards]
    assert "Rows" in labels


def test_kpi_cards_on_empty_df_does_not_raise():
    cards = kpi_cards(pd.DataFrame())
    assert cards == [{"label": "Rows", "value": "0"}]


def test_pandas_3_string_dtype_is_detected_as_categorical():
    """Regression test: pandas 3.x's default string dtype is NOT `object`,
    so a naive `dtype == object` check silently finds zero categorical
    columns. This must keep working regardless of the pandas version's
    default string backend."""
    df = pd.DataFrame({"region": ["Cairo", "Giza", "Cairo"], "revenue": [10, 20, 15]})
    assert str(df["region"].dtype) in ("object", "str", "string")
    fig = top_categories_bar(df)
    assert fig is not None
