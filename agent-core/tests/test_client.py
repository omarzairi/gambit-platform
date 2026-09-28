"""The agent must be wired to every MCP server the platform ships."""
from __future__ import annotations

import config
from mcp_client.client import build_mcp_client


def test_client_connects_to_every_server():
    urls = {name: conn["url"] for name, conn in build_mcp_client().connections.items()}
    assert urls == {
        "infra": config.MCP_INFRA_URL,
        "cicd": config.CICD_MCP_URL,
        "code_intel": config.CODE_INTEL_MCP_URL,
        "observability": config.OBSERVABILITY_MCP_URL,
    }
