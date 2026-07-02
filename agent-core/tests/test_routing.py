"""Tests for the human-in-the-loop routing guarantees.

These cover the pure decision logic (no LLM / no MCP needed): destructive
actions must route to the human gate, read-only actions bypass it, and the
approval parser is strict.
"""
import graph.build as gb
from langchain_core.messages import AIMessage, ToolMessage
from langgraph.graph import END


def _ai_with_tool(name: str) -> AIMessage:
    return AIMessage(
        content="",
        tool_calls=[{"name": name, "args": {"environment": "dev"}, "id": "call-1"}],
    )


def test_apply_routes_to_human_gate():
    state = {"messages": [_ai_with_tool("terraform_apply")]}
    assert gb.route_after_agent(state) == "human_gate"


def test_destroy_routes_to_human_gate():
    state = {"messages": [_ai_with_tool("terraform_destroy")]}
    assert gb.route_after_agent(state) == "human_gate"


def test_prefixed_destructive_name_still_gated():
    # langchain-mcp-adapters may prefix tool names; the gate must still catch it.
    state = {"messages": [_ai_with_tool("infra__terraform_apply")]}
    assert gb.route_after_agent(state) == "human_gate"


def test_plan_routes_straight_to_tools():
    state = {"messages": [_ai_with_tool("terraform_plan")]}
    assert gb.route_after_agent(state) == "tools"


def test_state_show_routes_straight_to_tools():
    state = {"messages": [_ai_with_tool("terraform_state_show")]}
    assert gb.route_after_agent(state) == "tools"


def test_no_tool_calls_ends():
    state = {"messages": [AIMessage(content="All done.")]}
    assert gb.route_after_agent(state) == END


def test_is_approval_accepts_affirmatives():
    for ok in ["yes", "Yes", " CONFIRM ", "approve", "ok", "y", "true"]:
        assert gb.is_approval(ok) is True


def test_is_approval_rejects_everything_else():
    for no in ["no", "n", "cancel", "", "maybe", "stop"]:
        assert gb.is_approval(no) is False


def test_latest_plan_output_found():
    messages = [
        ToolMessage(content="Plan: 3 to add", tool_call_id="c1", name="terraform_plan"),
        AIMessage(content="I'll apply now."),
    ]
    assert gb._latest_plan_output(messages) == "Plan: 3 to add"


def test_latest_plan_output_absent():
    messages = [AIMessage(content="hi")]
    assert gb._latest_plan_output(messages) is None


def test_cicd_tools_are_not_gated():
    # CI/CD tools are non-destructive; they must route straight to `tools`.
    for name in ["get_pipeline_status", "trigger_pipeline", "get_scan_report"]:
        state = {"messages": [_ai_with_tool(name)]}
        assert gb.route_after_agent(state) == "tools"
