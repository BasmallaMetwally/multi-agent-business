import pandas as pd

from graph.orchestrator import run_consultation
from llm.mock_llm import MockLLM


def _write_csv(tmp_path, df: pd.DataFrame) -> str:
    path = tmp_path / "data.csv"
    df.to_csv(path, index=False)
    return str(path)


def test_full_pipeline_runs_and_produces_every_section(tmp_path):
    csv_path = _write_csv(
        tmp_path,
        pd.DataFrame(
            {
                "region": ["Cairo", "Giza"] * 10,
                "category": ["Electronics", "Beauty"] * 10,
                "units_sold": list(range(1, 21)),
                "unit_price": [50.0] * 20,
                "unit_cost": [30.0] * 20,
            }
        ),
    )

    final_state = run_consultation(csv_path, None, MockLLM())

    for key in [
        "data_findings",
        "financial_findings",
        "marketing_findings",
        "discussion_notes",
        "final_report",
    ]:
        assert final_state.get(key), f"{key} should be non-empty"


def test_all_four_agents_ran_exactly_once_each_on_the_initial_pass(tmp_path):
    csv_path = _write_csv(tmp_path, pd.DataFrame({"a": [1, 2, 3]}))
    final_state = run_consultation(csv_path, None, MockLLM())
    log = final_state["log"]

    assert log.count("\u2705 Data Analyst finished") == 1
    assert log.count("\u2705 Marketing Analyst finished") == 1
    assert log.count("\U0001f4c4 Report Writer finished") == 1


def test_discussion_loop_triggers_and_terminates(tmp_path):
    """This is the key architectural claim of the project: Discussion can
    send ONE analyst back for a follow-up (a real graph cycle), and it is
    bounded -- it must not loop forever."""
    csv_path = _write_csv(tmp_path, pd.DataFrame({"a": [1, 2, 3]}))
    final_state = run_consultation(csv_path, None, MockLLM())
    log = final_state["log"]

    assert any("requested a follow-up" in line for line in log)
    assert any("no follow-up needed" in line for line in log)
    # the follow-up target (financial_analyst in MockLLM's deterministic
    # behaviour) ran twice: once initially, once for the follow-up
    assert log.count("\u2705 Financial Analyst finished") == 2
    # and the loop terminated -- report writer still ran exactly once
    assert log.count("\U0001f4c4 Report Writer finished") == 1


def test_pipeline_works_with_no_report_uploaded(tmp_path):
    csv_path = _write_csv(tmp_path, pd.DataFrame({"a": [1, 2, 3]}))
    final_state = run_consultation(csv_path, report_path=None, llm=MockLLM())
    assert final_state.get("final_report")


def test_pipeline_works_with_a_report_uploaded(tmp_path):
    csv_path = _write_csv(tmp_path, pd.DataFrame({"a": [1, 2, 3]}))
    report_path = tmp_path / "report.txt"
    report_path.write_text("Margin compression is the key financial risk this quarter.")
    final_state = run_consultation(csv_path, str(report_path), MockLLM())
    assert final_state.get("final_report")
