"""Append-only audit logging for every MCP tool invocation.

Responsible-agent design (vision §9): who/what/when/params/result for each call.
Writes one JSON object per line to ``AUDIT_LOG_PATH``.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

import config


def record(tool: str, params: dict[str, Any], status: str, returncode: int | None = None) -> None:
    """Append a single audit entry. Never raises into the caller."""
    entry = {
        "timestamp": datetime.now(timezone.utc).isoformat(),  # noqa: UP017 — datetime.UTC requires Python 3.11+
        "tool": tool,
        "params": params,
        "status": status,
        "returncode": returncode,
    }
    try:
        config.AUDIT_LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
        with open(config.AUDIT_LOG_PATH, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry) + "\n")
    except OSError:
        # Auditing must not take down a tool call; surface via stderr only.
        import sys

        print(f"[audit] failed to write entry for {tool}", file=sys.stderr)
