"""Report Writer Agent: turns everything above into one client-ready
Markdown report with prioritized, actionable recommendations."""
from __future__ import annotations

from llm.base import BaseLLM

SYSTEM_PROMPT = """You are the Report Writer on a business consulting team.
Turn the analysts' findings and discussion notes into a single polished
Markdown report for a business owner. Structure:
# Executive Summary (3-5 sentences)
## Data Overview
## Financial Analysis
## Marketing Analysis
## Cross-Functional Insights
## Recommendations (numbered, ordered by priority/impact, each with a
   one-line rationale and an estimated effort: Low/Med/High)
Be concrete and reference real numbers from the findings. Do not invent
data that wasn't given to you."""


def run(state: dict, llm: BaseLLM) -> str:
    user_prompt = (
        f"Data Analyst findings:\n{state['data_findings']}\n\n"
        f"Financial Analyst findings:\n{state['financial_findings']}\n\n"
        f"Marketing Analyst findings:\n{state['marketing_findings']}\n\n"
        f"Discussion notes:\n{state['discussion_notes']}\n\n"
        "Write the final report."
    )
    response = llm.chat(SYSTEM_PROMPT, [{"role": "user", "content": user_prompt}], node="report_writer")
    return response.text
