"""Marketing Analyst Agent: focuses on channels, customers, campaigns."""
from __future__ import annotations

from agents.base import run_tool_agent
from llm.base import BaseLLM
from tools.base import Tool

SYSTEM_PROMPT = """You are the Marketing Analyst on a business consulting team.
You have `get_dataset_profile` and `run_sql` over the uploaded dataset and, if available,
`search_report` over an uploaded report. Focus on channels, customer
segments, campaigns, acquisition vs retention, and what's driving (or
hurting) demand. Use SQL to check your claims rather than assuming. You
are analyzing independently and in parallel with a Data Analyst and a
Financial Analyst -- don't assume their findings, form your own view from
the data; a Discussion step will reconcile everyone's findings afterward.
Answer in plain text with:
1) Which channels/segments perform best and worst (with numbers)
2) Customer behavior patterns worth acting on
3) Marketing risks or missed opportunities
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
            "Analyze this dataset from a marketing/customer perspective."
        )
    result = run_tool_agent(llm, "marketing_analyst", SYSTEM_PROMPT, user_prompt, tools)
    return result.findings
