import pandas as pd
import pytest

from tools.sql_tool import Dataset, DatasetProfileTool, SqlTool


@pytest.fixture
def dataset() -> Dataset:
    df = pd.DataFrame(
        {
            "region": ["Cairo", "Cairo", "Giza", "Giza"],
            "category": ["Electronics", "Beauty", "Electronics", "Apparel"],
            "units_sold": [10, 5, 20, 8],
            "unit_price": [100.0, 20.0, 100.0, 30.0],
        }
    )
    return Dataset(df)


def test_schema_description_lists_all_columns(dataset):
    schema = dataset.schema_description()
    for col in ["region", "category", "units_sold", "unit_price"]:
        assert col in schema


def test_preview_returns_markdown_table(dataset):
    preview = dataset.preview(n=2)
    assert "|" in preview  # markdown table
    assert "Cairo" in preview


def test_run_sql_computes_correct_aggregate(dataset):
    out = dataset.run_sql(
        "SELECT category, SUM(units_sold) as total FROM dataset "
        "GROUP BY category ORDER BY total DESC"
    )
    assert "Electronics" in out
    assert "30" in out  # 10 + 20 electronics units


def test_run_sql_bad_query_returns_error_string_not_exception(dataset):
    out = dataset.run_sql("SELECT nonexistent_col FROM dataset")
    assert "SQL ERROR" in out


def test_run_sql_empty_result(dataset):
    out = dataset.run_sql("SELECT * FROM dataset WHERE region = 'Nowhere'")
    assert "no rows" in out.lower()


def test_sql_tool_blocks_non_select_statements(dataset):
    tool = SqlTool(dataset)
    assert "Only read-only" in tool.run(query="DROP TABLE dataset")
    assert "Only read-only" in tool.run(query="DELETE FROM dataset")
    assert "Only read-only" in tool.run(query="UPDATE dataset SET units_sold = 0")


@pytest.mark.parametrize(
    "query",
    [
        "WITH cte AS (SELECT 1) INSERT INTO dataset VALUES ('Alex', 'Books', 1, 9.0)",
        "WITH cte AS (SELECT 1) UPDATE dataset SET units_sold = 0",
        "WITH cte AS (SELECT 1) DELETE FROM dataset",
    ],
)
def test_sql_tool_blocks_writes_hidden_behind_ctes(dataset, query):
    tool = SqlTool(dataset)
    before = dataset.run_sql("SELECT COUNT(*) AS count FROM dataset")
    result = tool.run(query=query)
    after = dataset.run_sql("SELECT COUNT(*) AS count FROM dataset")
    assert "SQL ERROR" in result
    assert after == before


def test_sql_tool_allows_select_and_cte(dataset):
    tool = SqlTool(dataset)
    result = tool.run(query="SELECT * FROM dataset LIMIT 1;")
    assert "SQL ERROR" not in result
    result2 = tool.run(query="WITH t AS (SELECT * FROM dataset) SELECT * FROM t LIMIT 1")
    assert "SQL ERROR" not in result2


def test_dataset_profile_reports_quality_and_numeric_ranges(dataset):
    profile = DatasetProfileTool(dataset).run()
    assert "4 rows × 4 columns" in profile
    assert "region:" in profile
    assert "units_sold:" in profile
    assert "min=5" in profile
    assert "max=20" in profile


def test_sql_tool_rejects_overlong_query(dataset, monkeypatch):
    monkeypatch.setattr("tools.sql_tool.settings.max_sql_query_chars", 10)
    result = SqlTool(dataset).run("SELECT " + "x" * 20)
    assert "character limit" in result


def test_from_file_normalizes_column_names(tmp_path):
    csv_path = tmp_path / "test.csv"
    pd.DataFrame({"Order Date": ["2025-01-01"], "Units Sold": [5]}).to_csv(csv_path, index=False)
    ds = Dataset.from_file(str(csv_path))
    assert "Order_Date" in ds.df.columns
    assert "Units_Sold" in ds.df.columns
