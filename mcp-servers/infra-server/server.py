"""Gambit Infra MCP server.

Exposes a narrow, audited set of Terraform operations as MCP tools over
streamable-HTTP. The LLM agent never runs shell commands or holds cloud
credentials directly — it can only call these four tools, each of which is
logged to ``audit.log``.

Note on safety: ``terraform_apply`` and ``terraform_destroy`` run with
``-auto-approve`` here because the human-in-the-loop confirmation gate lives in
the Agent Core (a LangGraph interrupt node). A defense-in-depth approval token
on this server is planned for Phase 2 (vision §5.2 / §9).
"""
from __future__ import annotations

from collections.abc import Callable

import config
import terraform_runner as tf
from audit import record
from mcp.server.fastmcp import FastMCP
from terraform_runner import CommandResult

mcp = FastMCP("gambit-infra", host=config.MCP_HOST, port=config.MCP_PORT)


def _format(tool: str, status: str, res: CommandResult) -> str:
    return (
        f"[{tool}] status={status} returncode={res.returncode}\n"
        f"--- stdout ---\n{res.stdout.strip()}\n"
        f"--- stderr ---\n{res.stderr.strip()}"
    )


def _run_tool(
    tool_name: str,
    environment: str,
    action: Callable[[object], CommandResult],
    *,
    needs_init: bool = True,
    extra_params: dict | None = None,
) -> str:
    params = {"environment": environment}
    if extra_params:
        params.update(extra_params)

    try:
        env_dir = config.environment_dir(environment)
    except ValueError as exc:
        record(tool_name, params, "error")
        return f"[{tool_name}] error: {exc}"

    if needs_init:
        init_res = tf.ensure_init(env_dir)
        if init_res is not None and init_res.returncode != 0:
            record(tool_name, params, "error", init_res.returncode)
            return _format(tool_name, "init_failed", init_res)

    res = action(env_dir)
    status = "ok" if res.returncode == 0 else "error"
    record(tool_name, params, status, res.returncode)
    return _format(tool_name, status, res)


@mcp.tool()
def terraform_plan(environment: str = "dev") -> str:
    """Run `terraform plan` for an environment (default: "dev").

    Returns the human-readable plan showing what would change. Safe/read-only —
    creates no cloud resources. Use this before proposing an apply.
    """
    return _run_tool("terraform_plan", environment, tf.plan)


@mcp.tool()
def terraform_apply(environment: str = "dev") -> str:
    """Run `terraform apply -auto-approve` for an environment (default: "dev").

    DESTRUCTIVE: creates/modifies real cloud resources. The Agent Core must
    obtain explicit human confirmation (presenting the plan) before calling this.
    """
    return _run_tool("terraform_apply", environment, tf.apply)


@mcp.tool()
def terraform_destroy(environment: str = "dev") -> str:
    """Run `terraform destroy -auto-approve` for an environment (default: "dev").

    DESTRUCTIVE: tears down all resources in the environment. The Agent Core must
    obtain explicit human confirmation before calling this.
    """
    return _run_tool("terraform_destroy", environment, tf.destroy)


@mcp.tool()
def terraform_state_show(environment: str = "dev", address: str = "") -> str:
    """Inspect Terraform state for an environment (default: "dev").

    With `address`, shows that resource's attributes (`terraform state show`).
    Without it, lists all managed resource addresses (`terraform state list`).
    Read-only.
    """
    return _run_tool(
        "terraform_state_show",
        environment,
        lambda d: tf.state_show(d, address),
        extra_params={"address": address},
    )


if __name__ == "__main__":
    mcp.run(transport="streamable-http")
