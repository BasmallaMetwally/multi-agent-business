from llm.base import ToolSpec
from llm.mock_llm import MockLLM

RUN_SQL = ToolSpec(name="run_sql", description="run sql", input_schema={})


def test_mock_calls_tool_first_then_answers_in_text():
    llm = MockLLM()
    messages = [{"role": "user", "content": "hello"}]

    first = llm.chat("You are an analyst.", messages, tools=[RUN_SQL], node="data_analyst")
    assert first.wants_tool
    assert first.tool_calls[0].name == "run_sql"

    messages.append(
        {
            "role": "assistant",
            "content": first.text,
            "tool_calls": [
                {"id": first.tool_calls[0].id, "name": "run_sql", "input": first.tool_calls[0].input}
            ],
        }
    )
    messages.append(
        {"role": "tool", "content": {"tool_call_id": first.tool_calls[0].id, "output": "some data"}}
    )

    second = llm.chat("You are an analyst.", messages, tools=[RUN_SQL], node="data_analyst")
    assert not second.wants_tool
    assert "some data" in second.text


def test_mock_discussion_forces_exactly_one_followup_then_stops():
    llm = MockLLM()

    r1 = llm.chat(
        "moderator", [{"role": "user", "content": "..."}], node="discussion", force_tool="flag_followup"
    )
    assert r1.wants_tool
    assert r1.tool_calls[0].name == "flag_followup"
    assert r1.tool_calls[0].input["followup_agent"] == "financial_analyst"

    r2 = llm.chat(
        "moderator", [{"role": "user", "content": "..."}], node="discussion", force_tool="flag_followup"
    )
    assert r2.tool_calls[0].input["followup_agent"] == "none"


def test_mock_cost_is_always_zero():
    llm = MockLLM()
    llm.chat("sys", [{"role": "user", "content": "x"}])
    assert llm.cost_estimate_usd() == 0.0


def test_mock_profiles_then_queries_sql_when_both_tools_are_available():
    llm = MockLLM()
    profile = ToolSpec(name="get_dataset_profile", description="profile", input_schema={})
    messages = [{"role": "user", "content": "hello"}]

    first = llm.chat("sys", messages, tools=[profile, RUN_SQL], node="data_analyst")
    assert first.tool_calls[0].name == "get_dataset_profile"
    messages.extend(
        [
            {"role": "assistant", "content": "", "tool_calls": [{"id": "mock-profile", "name": "get_dataset_profile", "input": {}}]},
            {"role": "tool", "content": {"tool_call_id": "mock-profile", "output": "profile"}},
        ]
    )
    second = llm.chat("sys", messages, tools=[profile, RUN_SQL], node="data_analyst")
    assert second.tool_calls[0].name == "run_sql"
