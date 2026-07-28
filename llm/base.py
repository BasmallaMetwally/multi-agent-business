"""
Minimal, framework-agnostic LLM interface.

Every agent talks to the model through this interface only, so the exact
same agent/graph code runs unmodified against the real Claude API
(llm.claude_llm.ClaudeLLM) or the offline mock (llm.mock_llm.MockLLM)
used for demos and tests with no API key required.

This is intentionally NOT a LangChain BaseChatModel: LangGraph only
orchestrates the *graph* here, it does not require LangChain's model
abstraction, so each node is free to call Claude however it likes.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any


@dataclass
class ToolSpec:
    name: str
    description: str
    input_schema: dict[str, Any]


@dataclass
class ToolCall:
    id: str
    name: str
    input: dict[str, Any]


@dataclass
class LLMResponse:
    text: str = ""
    tool_calls: list[ToolCall] = field(default_factory=list)
    input_tokens: int = 0
    output_tokens: int = 0

    @property
    def wants_tool(self) -> bool:
        return len(self.tool_calls) > 0


class BaseLLM(ABC):
    """Common interface implemented by ClaudeLLM and MockLLM."""

    #: running totals, kept on the instance so a single LLM object can be
    #: shared across every node in one graph run and report usage at the end
    total_input_tokens: int = 0
    total_output_tokens: int = 0

    @abstractmethod
    def chat(
        self,
        system: str,
        messages: list[dict[str, Any]],
        tools: list[ToolSpec] | None = None,
        node: str = "",
        force_tool: str | None = None,
    ) -> LLMResponse:
        """
        messages: a list of turns shaped like:
            {"role": "user", "content": "..."}
            {"role": "assistant", "content": "...", "tool_calls": [{"id","name","input"}]}
            {"role": "tool", "content": {"tool_call_id": "...", "output": "..."}}

        node: name of the calling graph node (e.g. "data_analyst"), used
        for logging/mock behaviour -- never required for correctness.

        force_tool: if set, the model MUST call the tool with this name
        (Anthropic's `tool_choice={"type":"tool","name":...}`) instead of
        being merely offered it. Used for structured decisions (e.g. the
        discussion node's follow-up verdict) where free-text parsing
        would be fragile.
        """
        raise NotImplementedError

    def usage_summary(self) -> dict[str, int]:
        return {
            "input_tokens": self.total_input_tokens,
            "output_tokens": self.total_output_tokens,
        }

    def usage_for_node(self, node: str) -> dict[str, int | float]:
        """Return usage attributed to one agent; offline backends return zero."""
        return {"input_tokens": 0, "output_tokens": 0, "cost_usd": 0.0}
