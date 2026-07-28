"""Data Analyst Agent: explores the raw dataset with SQL and reports
quantitative patterns (trends, outliers, top/bottom performers)."""
from __future__ import annotations

from agents.base import run_tool_agent
from llm.base import BaseLLM
from tools.base import Tool

SYSTEM_PROMPT = """You are the Data Analyst on a business consulting team.
You have `get_dataset_profile` and `run_sql` tools over the uploaded dataset.
Start with the profile, then use SQL to explore the data (check the
schema/preview already given to you, then query for
distributions, trends over time, top/bottom segments, and anomalies).
After you have enough evidence, STOP calling tools and answer in plain
text with:
1) A short summary of what the dataset contains
2) 4-6 concrete, numbers-backed findings
3) Any data-quality caveats
Be specific: cite the numbers you found, not vague generalities."""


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
            "Explore this dataset and report your findings."
        )
    result = run_tool_agent(llm, "data_analyst", SYSTEM_PROMPT, user_prompt, tools)
    return result.findings
