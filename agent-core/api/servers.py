"""Reachability of the MCP servers, for the status list in the UI."""
from __future__ import annotations

import asyncio
from urllib.parse import urlsplit

import config

PROBE_TIMEOUT = 1.5


def _targets() -> dict[str, str]:
    return {
        "infra": config.MCP_INFRA_URL,
        "cicd": config.CICD_MCP_URL,
        "code_intel": config.CODE_INTEL_MCP_URL,
        "observability": config.OBSERVABILITY_MCP_URL,
    }


async def _reachable(url: str) -> bool:
    parts = urlsplit(url)
    port = parts.port or (443 if parts.scheme == "https" else 80)
    try:
        _, writer = await asyncio.wait_for(
            asyncio.open_connection(parts.hostname, port), PROBE_TIMEOUT
        )
    except (OSError, asyncio.TimeoutError):  # noqa: UP041 — distinct types before 3.11
        return False
    writer.close()
    return True


async def server_status() -> dict[str, bool]:
    """Probe every server at once. Only names are returned, never addresses."""
    targets = _targets()
    results = await asyncio.gather(*(_reachable(url) for url in targets.values()))
    return dict(zip(targets, results))  # noqa: B905 — strict= needs 3.10+
