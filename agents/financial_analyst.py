"""Financial Analyst Agent: focuses on revenue, cost, margin and growth."""
from __future__ import annotations

from agents.base import run_tool_agent
from llm.base import BaseLLM
from tools.base import Tool

SYSTEM_PROMPT = """You are the Financial Analyst on a business consulting team.
You have `get_dataset_profile` and `run_sql` over the uploaded dataset and, if available,
`search_report` over an uploaded report. Focus on revenue, cost, margin,
profitability and growth trends -- compute them with SQL rather than
guessing (e.g. revenue = units*price, margin = (price-cost)/price). You
are analyzing independently and in parallel with a Data Analyst and a
Marketing Analyst -- don't assume their findings, form your own view from
the data; a Discussion step will reconcile everyone's findings afterward.
Answer in plain text with:
1) Key financial metrics you computed (with numbers)
2) Where margin/profitability is strongest and weakest
3) Financial risks or red flags
Be specific and numbers-backed."""


def run(state: dict, llm: BaseLLM, tools: list[Tool]) -> str:
    if state.get("phase") == "followup" and state.get("discussion_notes"):
        user_prompt = (
            f"Dataset schema:\n{state['dataset_schema']}\n\n"
            "The consulting panel discussed your findings and has a follow-up:\n"
            f"{state['discussion_notes']}\n\n"
            "Dig deeper with SQL to specifically address the open question, "
            "then give an updated/expanded set of findings."
        )
    else:
        user_prompt = (
            f"Dataset schema:\n{state['dataset_schema']}\n\n"
            f"Preview:\n{state['dataset_preview']}\n\n"
            "Analyze the financial performance of this dataset."
        )
    result = run_tool_agent(llm, "financial_analyst", SYSTEM_PROMPT, user_prompt, tools)
    return result.findings
