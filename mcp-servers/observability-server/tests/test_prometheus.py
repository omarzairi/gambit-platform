from __future__ import annotations

import httpx
import prometheus as prom
import pytest


class _Resp:
    def __init__(self, body=None, status_code=200, text=""):
        self.status_code, self._body, self.text = status_code, body, text

    def json(self):
        if self._body is None:
            raise ValueError("not json")
        return self._body


@pytest.fixture
def serve(monkeypatch):
    """Stub the HTTP layer; returns the params each request was made with."""

    def install(resp):
        seen = {}

        def fake_get(url, params, timeout):
            seen.update(url=url, params=params)
            if isinstance(resp, Exception):
                raise resp
            return resp

        monkeypatch.setattr(httpx, "get", fake_get)
        return seen

    return install


def _ok(data):
    return _Resp({"status": "success", "data": data})


def test_query_returns_labels_and_values(serve):
    seen = serve(_ok({"resultType": "vector", "result": [
        {"metric": {"job": "agent-core"}, "value": [1, "1"]}]}))
    out = prom.query_metrics("up")
    assert out["series"] == [{"labels": {"job": "agent-core"}, "value": "1"}]
    assert seen["url"].endswith("/api/v1/query")
    assert seen["params"] == {"query": "up"}


def test_query_truncates_but_reports_the_true_total(serve):
    result = [{"metric": {"i": str(i)}, "value": [1, "1"]} for i in range(60)]
    serve(_ok({"resultType": "vector", "result": result}))
    out = prom.query_metrics("up")
    assert len(out["series"]) == prom.MAX_SERIES
    assert out["total"] == 60


def test_scalar_query(serve):
    serve(_ok({"resultType": "scalar", "result": [1, "42"]}))
    assert prom.query_metrics("42")["series"] == [{"labels": {}, "value": "42"}]


def test_range_selector_is_rejected_with_a_hint(serve):
    serve(_ok({"resultType": "matrix", "result": []}))
    out = prom.query_metrics("up[5m]")
    assert out["ok"] is False
    assert "rate(" in out["message"]


def test_bad_promql_surfaces_prometheus_error(serve):
    serve(_Resp({"status": "error", "error": "parse error"}, status_code=400))
    out = prom.query_metrics("up{")
    assert out == {"ok": False, "status_code": 400, "message": "parse error"}


def test_unreachable_and_non_json_responses_are_errors(serve):
    serve(httpx.ConnectError("refused"))
    assert prom.get_alerts()["ok"] is False
    serve(_Resp(None, status_code=502, text="bad gateway"))
    out = prom.get_alerts()
    assert out["status_code"] == 502
    assert "bad gateway" in out["message"]


def test_alerts_are_flattened(serve):
    serve(_ok({"alerts": [{
        "labels": {"alertname": "AgentCoreDown", "severity": "critical"},
        "annotations": {"summary": "down"}, "state": "firing", "activeAt": "T"}]}))
    assert prom.get_alerts()["alerts"] == [{
        "name": "AgentCoreDown", "severity": "critical", "state": "firing",
        "active_since": "T", "summary": "down"}]


def test_history_reports_duration_and_clamps_the_window(serve):
    seen = serve(_ok({"result": [{
        "metric": {"alertname": "A", "severity": "warning"},
        "values": [[100, "1"], [700, "1"]]}]}))
    out = prom.get_alert_history(hours=9999)
    step = seen["params"]["step"]
    assert out["hours"] == prom.MAX_HISTORY_HOURS
    assert out["history"][0]["first_seen"] == 100
    assert out["history"][0]["last_seen"] == 700
    assert out["history"][0]["firing_seconds_approx"] == 2 * step
