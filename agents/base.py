"""Shared tool-calling loop for analyst agents."""
from __future__ import annotations

from dataclasses import dataclass

from config import settings
from llm.base import BaseLLM, ToolSpec
from tools.base import Tool


@dataclass
class AgentResult:
    findings: str
    transcript: list[dict]


def run_tool_agent(
    llm: BaseLLM,
    node_name: str,
    system_prompt: str,
    user_prompt: str,
    tools: list[Tool],
    max_iterations: int | None = None,
) -> AgentResult:
    """Run one agent to completion. It may call tools up to
    `max_iterations` times, then must answer in plain text."""
    max_iterations = max_iterations or settings.max_tool_iterations
    tool_specs = [ToolSpec(t.name, t.description, t.input_schema) for t in tools]
    tools_by_name = {t.name: t for t in tools}

    messages: list[dict] = [{"role": "user", "content": user_prompt}]

    for _ in range(max_iterations):
        response = llm.chat(system_prompt, messages, tools=tool_specs, node=node_name)

        if not response.wants_tool:
            return AgentResult(findings=response.text, transcript=messages)

        messages.append(
            {
                "role": "assistant",
                "content": response.text,
                "tool_calls": [
                    {"id": tc.id, "name": tc.name, "input": tc.input} for tc in response.tool_calls
                ],
            }
        )
        for tc in response.tool_calls:
            tool = tools_by_name.get(tc.name)
            output = tool.run(**tc.input) if tool else f"Unknown tool: {tc.name}"
            messages.append({"role": "tool", "content": {"tool_call_id": tc.id, "output": output}})

    # Finish with the evidence already collected when the tool budget is used.
    final = llm.chat(system_prompt, messages, tools=None, node=node_name)
    return AgentResult(findings=final.text, transcript=messages)
