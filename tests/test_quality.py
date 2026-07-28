from reporting.quality import evaluate_report


def test_quality_rewards_complete_traceable_report():
    report = """## Data Overview
x
## Financial Analysis
x
## Marketing Analysis
x
## Recommendations
1. A
2. B
3. C
## Evidence & Sources
- Dataset
"""
    result = evaluate_report(report)
    assert result["score"] == 100
    assert result["has_evidence"] is True


def test_quality_identifies_missing_sections():
    result = evaluate_report("## Recommendations\n1. A")
    assert result["score"] < 100
    assert "Data Overview" in result["missing_sections"]
