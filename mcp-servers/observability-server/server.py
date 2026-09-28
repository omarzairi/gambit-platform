"""Gambit Observability MCP server.

Exposes read-only Prometheus queries as MCP tools over streamable-HTTP. Every
call is audited. Nothing here changes state, so the Agent Core does not gate it.
"""
from __future__ import annotations

import json

import config
import prometheus as prom
from audit import record
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("gambit-observability", host=config.MCP_HOST, port=config.MCP_PORT)


def _finish(tool: str, params: dict, result: dict) -> str:
    record(tool, params, "ok" if result["ok"] else "error", result["status_code"])
    return json.dumps(result, indent=2)


@mcp.tool()
def query_metrics(promql: str) -> str:
    """Run an instant PromQL query and return matching series (at most 50).

    Useful metrics: `up`, `gambit_agent_turns_total`,
    `gambit_agent_turn_duration_seconds_bucket`,
    `gambit_agent_tool_calls_requested_total`, `gambit_agent_gate_decisions_total`.
    """
    return _finish("query_metrics", {"promql": promql}, prom.query_metrics(promql))


@mcp.tool()
def get_alerts() -> str:
    """List alerts that are pending or firing right now."""
    return _finish("get_alerts", {}, prom.get_alerts())


@mcp.tool()
def get_alert_history(hours: int = 24) -> str:
    """List alerts that fired in the last `hours` (1-168) and for how long."""
    return _finish("get_alert_history", {"hours": hours}, prom.get_alert_history(hours))


if __name__ == "__main__":
    mcp.run(transport="streamable-http")
