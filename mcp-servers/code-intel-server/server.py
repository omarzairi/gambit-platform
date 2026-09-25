"""Gambit Code-Intel MCP server.

Exposes the RAG code-analysis engine as three audited MCP tools over
streamable-HTTP. Tool logic lives in tools.py (import-safe without the `mcp`
runtime); this module only binds it to FastMCP. The agent only ever calls these
tools, each logged to ``audit.log``.
"""
from __future__ import annotations

import config
import tools
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("gambit-code-intel", host=config.MCP_HOST, port=config.MCP_PORT)


@mcp.tool()
def analyze_repo(path: str = ".", query: str = "general code review", top_k: int = 20) -> str:
    """Analyze a repository with the RAG engine and return structured findings.

    `path` is resolved relative to the server's allowed base dir (TARGET_REPO_DIR)
    and rejected if it escapes it. Read-only. Returns a JSON report
    (`summary` + `findings[]`). Offline heuristic analysis by default; set
    CODE_INTEL_ANALYZER=llm for real LLM review.
    """
    return tools.run_analyze_repo(path, query, top_k)


@mcp.tool()
def analyze_diff(diff: str, query: str = "review changed code") -> str:
    """Analyze a unified diff (e.g. a PR) and return structured findings.

    Scans added lines for bugs/security/smells. Read-only. Returns a JSON report.
    """
    return tools.run_analyze_diff(diff, query)


@mcp.tool()
def get_refactor_suggestion(path: str, symbol: str = "") -> str:
    """Suggest refactors for one file, optionally narrowed to a symbol.

    `path` is resolved relative to TARGET_REPO_DIR and rejected if it escapes it.
    Read-only. Offline this returns Pylint refactor-category findings; with
    CODE_INTEL_ANALYZER=llm it adds model prose and a unified diff.
    """
    return tools.run_get_refactor_suggestion(path, symbol)


if __name__ == "__main__":
    mcp.run(transport="streamable-http")
