"""
Real Claude backend, talking to the Anthropic Messages API directly.

We use the raw `anthropic` SDK (not a LangChain chat-model wrapper) so
the tool-calling protocol is transparent and easy to reason about --
LangGraph handles orchestration, this class just handles one model call.
"""
from __future__ import annotations

from typing import Any
from threading import Lock

import anthropic

from config import DEFAULT_PRICING, MODEL_PRICING_USD_PER_MTOK, settings
from .base import BaseLLM, LLMResponse, ToolCall, ToolSpec


class ClaudeLLM(BaseLLM):
    def __init__(self, api_key: str, model: str, max_tokens: int = 1500):
        self._client = anthropic.Anthropic(
            api_key=api_key,
            timeout=settings.api_timeout_seconds,
            max_retries=settings.api_max_retries,
        )
        self._model = model
        self._max_tokens = max_tokens
        self.total_input_tokens = 0
        self.total_output_tokens = 0
        self._usage_lock = Lock()
        self._usage_by_node: dict[str, dict[str, int]] = {}

    def chat(
        self,
        system: str,
        messages: list[dict[str, Any]],
        tools: list[ToolSpec] | None = None,
        node: str = "",
        force_tool: str | None = None,
    ) -> LLMResponse:
        kwargs: dict[str, Any] = dict(
            model=self._model,
            max_tokens=self._max_tokens,
            system=system,
            messages=self._to_anthropic_messages(messages),
        )
        if tools:
            kwargs["tools"] = [
                {"name": t.name, "description": t.description, "input_schema": t.input_schema}
                for t in tools
            ]
        if force_tool:
            kwargs["tool_choice"] = {"type": "tool", "name": force_tool}

        try:
            response = self._client.messages.create(**kwargs)
        except anthropic.APIError as exc:
            raise LLMServiceError(
                "The Claude service could not complete this request. Please try again."
            ) from exc

        with self._usage_lock:
            self.total_input_tokens += response.usage.input_tokens
            self.total_output_tokens += response.usage.output_tokens
            usage = self._usage_by_node.setdefault(node or "unattributed", {"input_tokens": 0, "output_tokens": 0})
            usage["input_tokens"] += response.usage.input_tokens
            usage["output_tokens"] += response.usage.output_tokens

        text_parts: list[str] = []
        tool_calls: list[ToolCall] = []
        for block in response.content:
            if block.type == "text":
                text_parts.append(block.text)
            elif block.type == "tool_use":
                tool_calls.append(ToolCall(id=block.id, name=block.name, input=block.input))

        return LLMResponse(
            text="\n".join(text_parts),
            tool_calls=tool_calls,
            input_tokens=response.usage.input_tokens,
            output_tokens=response.usage.output_tokens,
        )

    def cost_estimate_usd(self) -> float:
        in_rate, out_rate = MODEL_PRICING_USD_PER_MTOK.get(self._model, DEFAULT_PRICING)
        return (self.total_input_tokens / 1_000_000) * in_rate + (
            self.total_output_tokens / 1_000_000
        ) * out_rate

    def usage_for_node(self, node: str) -> dict[str, int | float]:
        with self._usage_lock:
            usage = self._usage_by_node.get(node, {"input_tokens": 0, "output_tokens": 0}).copy()
        in_rate, out_rate = MODEL_PRICING_USD_PER_MTOK.get(self._model, DEFAULT_PRICING)
        return {
            **usage,
            "cost_usd": (usage["input_tokens"] / 1_000_000) * in_rate
            + (usage["output_tokens"] / 1_000_000) * out_rate,
        }

    @staticmethod
    def _to_anthropic_messages(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Translate our simple role/content turns into the Anthropic
        Messages API shape, including tool_use / tool_result blocks."""
        out: list[dict[str, Any]] = []
        for m in messages:
            if m["role"] == "tool":
                out.append(
                    {
                        "role": "user",
                        "content": [
                            {
                                "type": "tool_result",
                                "tool_use_id": m["content"]["tool_call_id"],
                                "content": m["content"]["output"],
                            }
                        ],
                    }
                )
            elif m["role"] == "assistant" and m.get("tool_calls"):
                blocks: list[dict[str, Any]] = []
                if m.get("content"):
                    blocks.append({"type": "text", "text": m["content"]})
                for tc in m["tool_calls"]:
                    blocks.append(
                        {"type": "tool_use", "id": tc["id"], "name": tc["name"], "input": tc["input"]}
                    )
                out.append({"role": "assistant", "content": blocks})
            else:
                out.append({"role": m["role"], "content": m["content"]})
        return out


class LLMServiceError(RuntimeError):
    """A safe, user-facing error for API failures and exhausted retries."""
