"""Tool logic for the Code-Intel MCP server, kept free of the `mcp` runtime so
it stays importable and testable on any Python (local dev is 3.9; `mcp` needs
3.10+). server.py binds these to FastMCP; the audit + path-guard behavior lives
here where it can be tested offline.
"""
from __future__ import annotations

import json

import code_intel
import config
from audit import record


def _counts(findings: list[code_intel.Finding]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for f in findings:
        counts[f.severity.value] = counts.get(f.severity.value, 0) + 1
    return counts


def _report(findings: list[code_intel.Finding]) -> str:
    return json.dumps(
        {
            "summary": {"total": len(findings), "by_severity": _counts(findings)},
            "findings": [f.to_dict() for f in findings],
        },
        indent=2,
    )


def run_analyze_repo(path: str = ".", query: str = "general code review", top_k: int = 20) -> str:
    """Resolve+guard the path, run the RAG engine, audit, and return a JSON report."""
    params = {"path": path, "query": query, "top_k": top_k}
    try:
        target = config.resolve_repo_path(path)
    except ValueError as exc:
        record("analyze_repo", params, "error")
        return f"[analyze_repo] error: {exc}"
    try:
        findings = code_intel.analyze_repo(str(target), query, top_k)
    except Exception as exc:
        record("analyze_repo", params, "error")
        return f"[analyze_repo] error: {exc}"
    record("analyze_repo", params, "ok")
    return _report(findings)


def run_analyze_diff(diff: str, query: str = "review changed code") -> str:
    """Run the RAG engine over a unified diff, audit, and return a JSON report."""
    params = {"query": query, "diff_bytes": len(diff)}
    try:
        findings = code_intel.analyze_diff(diff, query)
    except Exception as exc:
        record("analyze_diff", params, "error")
        return f"[analyze_diff] error: {exc}"
    record("analyze_diff", params, "ok")
    return _report(findings)


def run_get_refactor_suggestion(path: str, symbol: str = "") -> str:
    """Resolve+guard the path, ask the engine for refactor opportunities, audit."""
    params = {"path": path, "symbol": symbol}
    try:
        target = config.resolve_repo_path_file(path)
    except ValueError as exc:
        record("get_refactor_suggestion", params, "error")
        return f"[get_refactor_suggestion] error: {exc}"
    try:
        findings = code_intel.get_refactor_suggestion(str(target), symbol or None)
    except Exception as exc:
        record("get_refactor_suggestion", params, "error")
        return f"[get_refactor_suggestion] error: {exc}"
    record("get_refactor_suggestion", params, "ok")
    return _report(findings)
