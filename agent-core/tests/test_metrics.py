from __future__ import annotations

import metrics
from api import app as api
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage
from prometheus_client import REGISTRY


def _value(name, **labels):
    return REGISTRY.get_sample_value(name, labels) or 0.0


class _Graph:
    def __init__(self, result=None, error=None):
        self.result, self.error = result, error

    async def ainvoke(self, inputs, cfg):
        if self.error:
            raise self.error
        return self.result

    async def aget_state(self, cfg):
        return None


def _chat(graph):
    with TestClient(api.app) as client:
        api.app.state.graph = graph
        status = client.post("/chat", json={"thread_id": "t", "message": "hi"}).status_code
        return status, client.get("/metrics")


def test_completed_turn_is_counted_and_exposed():
    before = _value("gambit_agent_turns_total", endpoint="chat", outcome="complete")
    status, exposed = _chat(_Graph({"messages": [AIMessage(content="hello")]}))
    assert status == 200
    assert _value("gambit_agent_turns_total", endpoint="chat", outcome="complete") == before + 1
    assert "gambit_agent_turn_duration_seconds_bucket" in exposed.text


def test_failed_turn_is_counted_as_error():
    before = _value("gambit_agent_turns_total", endpoint="chat", outcome="error")
    status, _ = _chat(_Graph(error=RuntimeError("boom")))
    assert status == 500
    assert _value("gambit_agent_turns_total", endpoint="chat", outcome="error") == before + 1


def test_unreachable_mcp_server_is_counted_as_error(monkeypatch):
    async def fail():
        raise ConnectionError("refused")

    monkeypatch.setattr(api, "load_tools", fail)
    before = _value("gambit_agent_turns_total", endpoint="chat", outcome="error")
    status, _ = _chat(None)
    assert status == 503
    assert _value("gambit_agent_turns_total", endpoint="chat", outcome="error") == before + 1


def test_invented_tool_names_share_one_label():
    before = _value("gambit_agent_tool_calls_requested_total", tool="unknown")
    metrics.count_tool_calls([{"name": "rm_rf"}, {"name": "sudo"}], {"terraform_plan"})
    assert _value("gambit_agent_tool_calls_requested_total", tool="unknown") == before + 2
