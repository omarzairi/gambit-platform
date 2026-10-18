from __future__ import annotations

from api.steps import turn_steps
from graph.build import DECLINED
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage


def _tool(name, content="ok", **kw):
    return ToolMessage(content=content, name=name, tool_call_id=name, **kw)


def test_only_the_latest_turn_is_reported_in_order():
    messages = [HumanMessage("a"), _tool("get_alerts"), AIMessage("x"),
                HumanMessage("b"), _tool("terraform_plan"), _tool("terraform_apply"), AIMessage("y")]
    assert [s["tool"] for s in turn_steps(messages)] == ["terraform_plan", "terraform_apply"]


def test_declined_and_failed_calls_are_not_reported_as_done():
    messages = [HumanMessage("a"), _tool("terraform_apply", DECLINED), _tool("get_alerts", status="error")]
    assert [s["status"] for s in turn_steps(messages)] == ["declined", "error"]


def test_a_turn_without_tools_has_no_steps():
    assert turn_steps([HumanMessage("a"), AIMessage("hi")]) == []
