"""
Discussion / Moderator step: makes the three analysts' findings talk to
each other -- surfaces agreement, tension, and (sometimes) sends one
analyst back for a follow-up before the report gets written.

This is the one part of the graph that is NOT a straight line: it is a
genuine cycle (discussion -> analyst -> discussion), which is exactly
what LangGraph is for and a plain prompt chain cannot express.

The follow-up decision is captured with a forced tool call
(`flag_followup`) rather than a free-text marker: Claude MUST call this
tool (tool_choice={"type":"tool","name":"flag_followup"}), so the
decision is schema-validated instead of regex-parsed out of prose. This
is the more robust pattern for any structured control-flow decision a
graph needs to make.
"""
from __future__ import annotations

from llm.base import BaseLLM, ToolSpec

SYSTEM_PROMPT = """You are the Lead Consultant moderating a discussion
between three analysts (Data, Financial, Marketing) who each analyzed the
same business independently. Read all three findings and call
`flag_followup` with:
- notes: where they agree and reinforce each other, any tension or
  contradiction between them (e.g. marketing wants more spend somewhere
  financial analysis shows thin margins), and the 3-5 cross-functional
  insights that matter most for the final recommendations.
- followup_agent: which analyst should take one more look, if a genuinely
  important question is still open that another round could resolve --
  or "none" if the findings are solid enough to write up. Default to
  "none"; only ask for a follow-up if it would meaningfully change the
  recommendations."""

FLAG_FOLLOWUP = ToolSpec(
    name="flag_followup",
    description="Record your discussion synthesis and follow-up decision.",
    input_schema={
        "type": "object",
        "properties": {
            "notes": {
                "type": "string",
                "description": "Discussion synthesis: agreements, tensions, and top cross-functional insights.",
            },
            "followup_agent": {
                "type": "string",
                "enum": ["data_analyst", "financial_analyst", "marketing_analyst", "none"],
                "description": "Which analyst should take a second look, or 'none'.",
            },
        },
        "required": ["notes", "followup_agent"],
    },
)


def run(state: dict, llm: BaseLLM) -> tuple[str, str | None]:
    user_prompt = (
        f"Data Analyst findings:\n{state['data_findings']}\n\n"
        f"Financial Analyst findings:\n{state['financial_findings']}\n\n"
        f"Marketing Analyst findings:\n{state['marketing_findings']}\n\n"
        + (
            f"Previous discussion notes:\n{state['discussion_notes']}\n\n"
            if state.get("discussion_notes")
            else ""
        )
        + "Moderate this discussion by calling flag_followup."
    )
    response = llm.chat(
        SYSTEM_PROMPT,
        [{"role": "user", "content": user_prompt}],
        tools=[FLAG_FOLLOWUP],
        node="discussion",
        force_tool="flag_followup",
    )

    if response.tool_calls:
        args = response.tool_calls[0].input
        notes = args.get("notes", "").strip() or "(no notes provided)"
        followup = args.get("followup_agent", "none")
        return notes, (None if followup == "none" else followup)

    # Extremely defensive fallback in case a model ever ignores tool_choice.
    return response.text or "(no discussion notes produced)", None
