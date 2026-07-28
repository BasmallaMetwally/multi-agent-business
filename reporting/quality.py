"""Deterministic checks for report completeness and traceability."""
from __future__ import annotations

import re

REQUIRED_SECTIONS = ("Data Overview", "Financial Analysis", "Marketing Analysis", "Recommendations")


def evaluate_report(report: str) -> dict[str, int | bool | list[str]]:
    missing = [section for section in REQUIRED_SECTIONS if f"## {section}" not in report]
    recommendations = len(re.findall(r"^\d+\.\s+", report, flags=re.MULTILINE))
    has_evidence = "## Evidence & Sources" in report
    score = max(0, 100 - 15 * len(missing) - max(0, 3 - recommendations) * 10 - (0 if has_evidence else 20))
    return {
        "score": score,
        "missing_sections": missing,
        "recommendation_count": recommendations,
        "has_evidence": has_evidence,
    }
