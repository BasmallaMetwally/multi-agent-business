"""LangGraph workflow for the business-consulting pipeline."""
from __future__ import annotations

import operator
import time
from typing import Annotated, TypedDict

from langgraph.graph import END, START, StateGraph

from agents import data_analyst, discussion, financial_analyst, marketing_analyst, report_writer
from config import settings
from llm.base import BaseLLM
from observability import log_event
from reporting.quality import evaluate_report
from tools.base import Tool
from tools.rag_tool import ReportIndex, ReportSearchTool
from tools.sql_tool import Dataset, DatasetProfileTool, SqlTool


class ConsultantState(TypedDict, total=False):
    dataset_schema: str
    dataset_preview: str
    data_findings: str
    financial_findings: str
    marketing_findings: str
    discussion_notes: str
    discussion_round: int
    phase: str  # "chain" | "followup" | "done"
    followup_target: str
    final_report: str
    report_quality: dict
    agent_metrics: Annotated[list[dict], operator.add]
    # Parallel nodes append to the shared run log.
    log: Annotated[list[str], operator.add]


def build_graph(llm: BaseLLM, dataset: Dataset, report_index: ReportIndex):
    sql_tool = SqlTool(dataset)
    profile_tool = DatasetProfileTool(dataset)
    rag_tool = ReportSearchTool(report_index)
    analyst_tools: list[Tool] = [profile_tool, sql_tool, rag_tool]

    def call_metric(node: str, started: float, before: dict[str, int | float]) -> dict:
        after = llm.usage_for_node(node)
        return {
            "agent": node,
            "duration_ms": round((time.perf_counter() - started) * 1000),
            "input_tokens": int(after["input_tokens"] - before["input_tokens"]),
            "output_tokens": int(after["output_tokens"] - before["output_tokens"]),
            "cost_usd": round(float(after["cost_usd"] - before["cost_usd"]), 6),
        }

    def data_analyst_node(state: ConsultantState) -> ConsultantState:
        started = time.perf_counter()
        before = llm.usage_for_node("data_analyst")
        findings = data_analyst.run(state, llm, analyst_tools)
        metric = call_metric("data_analyst", started, before)
        log_event("agent_completed", **metric)
        return {"data_findings": findings, "agent_metrics": [metric], "log": ["\u2705 Data Analyst finished"]}

    def financial_analyst_node(state: ConsultantState) -> ConsultantState:
        started = time.perf_counter()
        before = llm.usage_for_node("financial_analyst")
        findings = financial_analyst.run(state, llm, analyst_tools)
        metric = call_metric("financial_analyst", started, before)
        log_event("agent_completed", **metric)
        return {"financial_findings": findings, "agent_metrics": [metric], "log": ["\u2705 Financial Analyst finished"]}

    def marketing_analyst_node(state: ConsultantState) -> ConsultantState:
        started = time.perf_counter()
        before = llm.usage_for_node("marketing_analyst")
        findings = marketing_analyst.run(state, llm, analyst_tools)
        metric = call_metric("marketing_analyst", started, before)
        log_event("agent_completed", **metric)
        return {"marketing_findings": findings, "agent_metrics": [metric], "log": ["\u2705 Marketing Analyst finished"]}

    def discussion_node(state: ConsultantState) -> ConsultantState:
        started = time.perf_counter()
        before = llm.usage_for_node("discussion")
        notes, followup = discussion.run(state, llm)
        round_ = state.get("discussion_round", 0)
        log_msg = f"\U0001f4ac Discussion round {round_ + 1} finished"
        metric = call_metric("discussion", started, before)
        log_event("agent_completed", **metric)

        if followup and round_ < settings.max_discussion_rounds:
            return {
                "discussion_notes": notes,
                "phase": "followup",
                "discussion_round": round_ + 1,
                "followup_target": followup,
                "agent_metrics": [metric],
                "log": [log_msg + f" -> requested a follow-up from {followup}"],
            }
        return {
            "discussion_notes": notes,
            "phase": "done",
            "agent_metrics": [metric],
            "log": [log_msg + " -> no follow-up needed"],
        }

    def report_writer_node(state: ConsultantState) -> ConsultantState:
        started = time.perf_counter()
        before = llm.usage_for_node("report_writer")
        report = report_writer.run(state, llm)
        evidence = ["## Evidence & Sources", "- Dataset: uploaded dataset loaded into the `dataset` table."]
        if sql_tool.history:
            evidence.append("- SQL queries executed:")
            evidence.extend(f"  - `{query}`" for query in sql_tool.history)
        if rag_tool.history:
            evidence.append("- Report searches executed:")
            evidence.extend(f"  - `{query}`" for query in rag_tool.history)
        report = report.rstrip() + "\n\n" + "\n".join(evidence) + "\n"
        quality = evaluate_report(report)
        metric = call_metric("report_writer", started, before)
        log_event("report_completed", **metric, quality_score=quality["score"])
        return {
            "final_report": report,
            "report_quality": quality,
            "agent_metrics": [metric],
            "log": ["\U0001f4c4 Report Writer finished", f"\U0001f4cb Report quality: {quality['score']}/100"],
        }

    def route_after_discussion(state: ConsultantState) -> str:
        if state.get("phase") == "followup":
            return state["followup_target"]
        return "report_writer"

    graph = StateGraph(ConsultantState)
    graph.add_node("data_analyst", data_analyst_node)
    graph.add_node("financial_analyst", financial_analyst_node)
    graph.add_node("marketing_analyst", marketing_analyst_node)
    graph.add_node("discussion", discussion_node)
    graph.add_node("report_writer", report_writer_node)

    # Run independent analyses before moderation.
    graph.add_edge(START, "data_analyst")
    graph.add_edge(START, "financial_analyst")
    graph.add_edge(START, "marketing_analyst")

    # Initial branches converge in discussion; follow-ups return here too.
    graph.add_edge("data_analyst", "discussion")
    graph.add_edge("financial_analyst", "discussion")
    graph.add_edge("marketing_analyst", "discussion")

    graph.add_conditional_edges(
        "discussion",
        route_after_discussion,
        {
            "data_analyst": "data_analyst",
            "financial_analyst": "financial_analyst",
            "marketing_analyst": "marketing_analyst",
            "report_writer": "report_writer",
        },
    )
    graph.add_edge("report_writer", END)

    return graph.compile()


def run_consultation(dataset_path: str, report_path: str | None, llm: BaseLLM) -> ConsultantState:
    """Convenience wrapper used by both the CLI and the Streamlit app."""
    dataset = Dataset.from_file(dataset_path)
    report_index = ReportIndex.from_file(report_path) if report_path else ReportIndex([])

    app = build_graph(llm, dataset, report_index)
    initial_state: ConsultantState = {
        "dataset_schema": dataset.schema_description(),
        "dataset_preview": dataset.preview(),
        "phase": "chain",
        "discussion_round": 0,
        "log": [],
    }
    return app.invoke(initial_state, config={"recursion_limit": 50})
