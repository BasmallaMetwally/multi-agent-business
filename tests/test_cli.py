"""
Exercises main.py as a real subprocess (not by importing its functions),
since argument parsing, file writing, and the HTML-generation code path
inside main() are otherwise never covered by the other test modules,
which all call graph.orchestrator.run_consultation directly.
"""
import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def _run_cli(*args: str, cwd: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(PROJECT_ROOT / "main.py"), *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        timeout=60,
    )


def test_cli_demo_mode_produces_markdown_and_html(tmp_path):
    output_md = tmp_path / "report.md"
    result = _run_cli(
        "--data",
        str(PROJECT_ROOT / "data" / "sample_sales.csv"),
        "--demo",
        "--output",
        str(output_md),
        cwd=PROJECT_ROOT,
    )
    assert result.returncode == 0, result.stderr
    assert output_md.exists()
    assert output_md.with_suffix(".html").exists()
    assert "Executive Summary" in output_md.read_text()


def test_cli_no_html_flag_skips_html_output(tmp_path):
    output_md = tmp_path / "report.md"
    result = _run_cli(
        "--data",
        str(PROJECT_ROOT / "data" / "sample_sales.csv"),
        "--demo",
        "--output",
        str(output_md),
        "--no-html",
        cwd=PROJECT_ROOT,
    )
    assert result.returncode == 0, result.stderr
    assert output_md.exists()
    assert not output_md.with_suffix(".html").exists()


def test_cli_prints_discussion_followup_loop_in_log(tmp_path):
    output_md = tmp_path / "report.md"
    result = _run_cli(
        "--data",
        str(PROJECT_ROOT / "data" / "sample_sales.csv"),
        "--demo",
        "--output",
        str(output_md),
        cwd=PROJECT_ROOT,
    )
    assert "requested a follow-up" in result.stdout
    assert "no follow-up needed" in result.stdout


def test_cli_with_report_argument(tmp_path):
    output_md = tmp_path / "report.md"
    result = _run_cli(
        "--data",
        str(PROJECT_ROOT / "data" / "sample_sales.csv"),
        "--report",
        str(PROJECT_ROOT / "data" / "sample_report.txt"),
        "--demo",
        "--output",
        str(output_md),
        cwd=PROJECT_ROOT,
    )
    assert result.returncode == 0, result.stderr
    assert output_md.exists()


def test_cli_missing_data_argument_fails_cleanly(tmp_path):
    result = _run_cli("--demo", cwd=PROJECT_ROOT)
    assert result.returncode != 0
    assert "--data" in result.stderr or "required" in result.stderr.lower()
