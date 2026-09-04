"""The safety guarantee, end to end: a compiled graph with a scripted model.

test_routing.py covers the routing function; these prove that nothing executes
until a human approves, and that a denial really executes nothing.
"""
from __future__ import annotations

import asyncio

import graph.build as gb
import pytest
from langchain_core.messages import AIMessage, HumanMessage
from langchain_core.tools import tool
from langgraph.types import Command

CFG = {"configurable": {"thread_id": "t"}}


class ScriptedModel:
    """Proposes an apply, then closes the turn once it has a tool result."""

    def bind_tools(self, tools):
        return self

    async def ainvoke(self, messages):
        if messages[-1].type == "tool":
            return AIMessage(content=f"done: {messages[-1].content}")
        call = {"name": "terraform_apply", "args": {"environment": "dev"}, "id": "c1"}
        return AIMessage(content="", tool_calls=[call])


@pytest.fixture
def gated(monkeypatch):
    executed = []

    @tool
    def terraform_apply(environment: str) -> str:
        """Apply."""
        executed.append(environment)
        return "applied"

    monkeypatch.setattr(gb, "init_chat_model", lambda *a, **k: ScriptedModel())
    return gb.build_graph([terraform_apply]), executed


def _run(graph, *inputs):
    async def go():
        result = None
        for item in inputs:
            result = await graph.ainvoke(item, CFG)
        return result

    return asyncio.run(go())


ASK = {"messages": [HumanMessage(content="apply dev")]}


def test_apply_does_not_run_before_confirmation(gated):
    graph, executed = gated
    _run(graph, ASK)
    assert executed == []


def test_apply_runs_once_after_approval(gated):
    graph, executed = gated
    result = _run(graph, ASK, Command(resume="yes"))
    assert executed == ["dev"]
    assert result["messages"][-1].content == "done: applied"


def test_denial_executes_nothing_and_tells_the_model(gated):
    graph, executed = gated
    result = _run(graph, ASK, Command(resume="no"))
    assert executed == []
    assert "NOT executed" in result["messages"][-1].content
