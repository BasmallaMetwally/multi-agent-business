"""Deterministic offline LLM used by tests and demo mode."""
from __future__ import annotations

import re
from typing import Any

from .base import BaseLLM, LLMResponse, ToolCall, ToolSpec

_DEFAULT_TOOL_ARGS: dict[str, dict[str, Any]] = {
    "run_sql": {"query": "SELECT * FROM dataset LIMIT 5;"},
    "search_report": {"query": "key findings and strategic priorities"},
}


class MockLLM(BaseLLM):
    """Rule-based fallback for demo mode and tests."""

    def __init__(self) -> None:
        self._discussion_calls = 0
        self.total_input_tokens = 0
        self.total_output_tokens = 0

    def chat(
        self,
        system: str,
        messages: list[dict[str, Any]],
        tools: list[ToolSpec] | None = None,
        node: str = "",
        force_tool: str | None = None,
    ) -> LLMResponse:
        if force_tool == "flag_followup":
            self._discussion_calls += 1
            followup = "financial_analyst" if self._discussion_calls == 1 else "none"
            notes = self._synthesize(system, messages)
            return LLMResponse(
                tool_calls=[
                    ToolCall(
                        id=f"mock-flag-{self._discussion_calls}",
                        name="flag_followup",
                        input={"notes": notes, "followup_agent": followup},
                    )
                ]
            )

        tool_results = [m for m in messages if m["role"] == "tool"]
        if tools and not tool_results:
            # Profile the dataset before issuing a sample query.
            tool = next((t for t in tools if t.name == "get_dataset_profile"), tools[0])
            args = _DEFAULT_TOOL_ARGS.get(tool.name, {})
            return LLMResponse(tool_calls=[ToolCall(id="mock-profile", name=tool.name, input=args)])
        if tools and node.endswith("analyst"):
            called_tool_names = {
                call["name"]
                for message in messages
                if message["role"] == "assistant"
                for call in message.get("tool_calls", [])
            }
            has_profile = "get_dataset_profile" in called_tool_names
            has_sql = "run_sql" in called_tool_names
            sql_tool = next((t for t in tools if t.name == "run_sql"), None)
            if has_profile and not has_sql and sql_tool:
                return LLMResponse(
                    tool_calls=[
                        ToolCall(
                            id="mock-sql-1",
                            name=sql_tool.name,
                            input=_DEFAULT_TOOL_ARGS[sql_tool.name],
                        )
                    ]
                )

        if node == "report_writer":
            return LLMResponse(text=self._synthesize_report(messages))

        return LLMResponse(text=self._synthesize(system, messages))

    def cost_estimate_usd(self) -> float:
        return 0.0

    @staticmethod
    def _synthesize_report(messages: list[dict[str, Any]]) -> str:
        """Build a structured demo report from the agent outputs."""
        user_msg = next((m["content"] for m in messages if m["role"] == "user"), "")

        def _extract(label: str) -> str:
            section_labels = (
                "Data Analyst findings|Financial Analyst findings|Marketing Analyst findings|"
                "Discussion notes|Write the final report"
            )
            pattern = rf"{re.escape(label)}:\n(.*?)(?=\n\n(?:{section_labels}):\n|\Z)"
            match = re.search(pattern, user_msg, re.DOTALL)
            return match.group(1).strip()[:400] if match else "(not available)"

        data = _extract("Data Analyst findings")
        fin = _extract("Financial Analyst findings")
        mkt = _extract("Marketing Analyst findings")
        disc = _extract("Discussion notes")

        return f"""# Executive Summary
[DEMO MODE] This report was assembled from four independent agent passes over the uploaded dataset. Overall, the data shows clear differences in performance across segments, with margin and channel effectiveness identified as the two biggest levers. This is placeholder prose -- connect a real `ANTHROPIC_API_KEY` for genuine Claude-written analysis.

## Data Overview
{data}

## Financial Analysis
{fin}

## Marketing Analysis
{mkt}

## Cross-Functional Insights
{disc}

## Recommendations
1. **Investigate the top-performing segment identified above and reallocate budget toward it** -- rationale: concentrating spend where returns are already proven compounds gains fastest. (Effort: Low)
2. **Set a monthly margin-review checkpoint for the weakest category found above** -- rationale: catching margin erosion early is cheaper than correcting it after a quarter of losses. (Effort: Medium)
3. **Pilot a retention-focused offer for the customer segment with the weakest repeat-purchase signal** -- rationale: retention is typically cheaper than acquisition and compounds over time. (Effort: Medium)
4. **Build a lightweight weekly dashboard tracking the KPIs surfaced in this report** -- rationale: turns a one-time analysis into an ongoing decision tool. (Effort: High)
"""

    @staticmethod
    def _synthesize(system: str, messages: list[dict[str, Any]]) -> str:
        tool_outputs = [m["content"]["output"] for m in messages if m["role"] == "tool"]
        if tool_outputs:
            # Prefer the focused query result over the longer profile.
            context = "\n".join(reversed(tool_outputs))
        else:
            user_msgs = [m["content"] for m in messages if m["role"] == "user"]
            context = user_msgs[-1] if user_msgs else ""
        context = context[:1000]
        role_hint = system.splitlines()[0].strip() if system else "Analyst"

        return (
            f"[DEMO MODE - {role_hint}]\n"
            "This is a rule-based placeholder, not a real model output.\n\n"
            f"Input reviewed:\n{context}\n\n"
            "Connect a real ANTHROPIC_API_KEY (see .env.example) to replace this "
            "with genuine Claude-written analysis and recommendations."
        )
