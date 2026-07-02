"""Gambit CI/CD MCP server.

Exposes GitHub Actions operations as MCP tools over streamable-HTTP. Read/mutate
via the GitHub REST API only; every call is audited. All tools are
non-destructive (no infra changes), so the Agent Core does not gate them.
"""
from __future__ import annotations

from mcp.server.fastmcp import FastMCP

import config
import github_client as gh
from audit import record

mcp = FastMCP("gambit-cicd", host=config.MCP_HOST, port=config.MCP_PORT)


def _fmt(title: str, result: dict) -> str:
    lines = [f"[{title}] ok={result.get('ok')} status={result.get('status_code')}"]
    for key, value in result.items():
        if key in ("ok", "status_code"):
            continue
        lines.append(f"{key}: {value}")
    return "\n".join(lines)


@mcp.tool()
def trigger_pipeline(workflow: str = "ci.yml", ref: str = "main") -> str:
    """Trigger a GitHub Actions workflow run (workflow_dispatch).

    `workflow` is a workflow file name (e.g. "ci.yml" or "security.yml").
    """
    result = gh.trigger_pipeline(workflow, ref)
    record("trigger_pipeline", {"workflow": workflow, "ref": ref},
           "ok" if result["ok"] else "error", result["status_code"])
    return _fmt("trigger_pipeline", result)


@mcp.tool()
def get_pipeline_status(run_id: int = 0) -> str:
    """Get the latest workflow run (run_id=0) or a specific run's status."""
    result = gh.get_pipeline_status(run_id or None)
    record("get_pipeline_status", {"run_id": run_id},
           "ok" if result["ok"] else "error", result["status_code"])
    return _fmt("get_pipeline_status", result)


@mcp.tool()
def get_scan_report(run_id: int = 0) -> str:
    """Summarize a run's security jobs (pass/fail) + artifacts. run_id=0 = latest."""
    result = gh.get_scan_report(run_id or None)
    record("get_scan_report", {"run_id": run_id},
           "ok" if result["ok"] else "error", result["status_code"])
    return _fmt("get_scan_report", result)


if __name__ == "__main__":
    mcp.run(transport="streamable-http")
