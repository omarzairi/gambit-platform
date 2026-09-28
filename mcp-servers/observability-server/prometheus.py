"""Thin, read-only wrapper over the Prometheus HTTP API.

Only this module talks HTTP. It calls query endpoints and nothing else, so the
agent cannot change monitoring state through it.
"""
from __future__ import annotations

import time

import config
import httpx

_TIMEOUT = 15.0
MAX_SERIES = 50  # keep a broad query from flooding the model's context
MAX_HISTORY_HOURS = 168
_HISTORY_POINTS = 1000


def _get(path: str, params: dict | None = None) -> dict:
    """GET a Prometheus API path; returns {ok, status_code, data | message}."""
    try:
        resp = httpx.get(f"{config.PROMETHEUS_URL}{path}", params=params, timeout=_TIMEOUT)
    except httpx.HTTPError as exc:
        return {"ok": False, "status_code": 0, "message": f"request failed: {exc}"}
    try:
        body = resp.json()
    except ValueError:
        body = {}
    if resp.status_code != 200 or body.get("status") != "success":
        message = body.get("error") or f"unexpected response: {resp.text[:300]}"
        return {"ok": False, "status_code": resp.status_code, "message": message}
    return {"ok": True, "status_code": 200, "data": body["data"]}


def query_metrics(promql: str) -> dict:
    """Run an instant PromQL query."""
    out = _get("/api/v1/query", {"query": promql})
    if not out["ok"]:
        return out
    data = out.pop("data")
    kind, result = data["resultType"], data["result"]
    if kind == "matrix":
        message = "range selectors are not supported; wrap it, e.g. rate(x[5m])"
        return {"ok": False, "status_code": 200, "message": message}
    if kind != "vector":  # scalar/string: a single [timestamp, value] pair
        return {**out, "total": 1, "series": [{"labels": {}, "value": result[1]}]}
    series = [{"labels": s["metric"], "value": s["value"][1]} for s in result[:MAX_SERIES]]
    return {**out, "total": len(result), "series": series}


def get_alerts() -> dict:
    """Alerts that are pending or firing right now."""
    out = _get("/api/v1/alerts")
    if not out["ok"]:
        return out
    alerts = [
        {
            "name": a["labels"].get("alertname"),
            "severity": a["labels"].get("severity"),
            "state": a["state"],
            "active_since": a.get("activeAt"),
            "summary": a.get("annotations", {}).get("summary"),
        }
        for a in out.pop("data")["alerts"]
    ]
    return {**out, "alerts": alerts}


def get_alert_history(hours: int = 24) -> dict:
    """Which alerts fired over the last `hours`, and for roughly how long."""
    hours = max(1, min(hours, MAX_HISTORY_HOURS))
    end = time.time()
    step = max(15, hours * 3600 // _HISTORY_POINTS)
    out = _get(
        "/api/v1/query_range",
        {
            "query": 'ALERTS{alertstate="firing"}',
            "start": end - hours * 3600,
            "end": end,
            "step": step,
        },
    )
    if not out["ok"]:
        return out
    history = [
        {
            "name": s["metric"].get("alertname"),
            "severity": s["metric"].get("severity"),
            "first_seen": s["values"][0][0],
            "last_seen": s["values"][-1][0],
            "firing_seconds_approx": len(s["values"]) * step,
        }
        for s in out.pop("data")["result"]
    ]
    return {**out, "hours": hours, "history": history}
