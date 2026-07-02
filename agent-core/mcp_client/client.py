"""Client for the Infra MCP server.

Uses `langchain-mcp-adapters` to connect over streamable-HTTP and expose the
server's tools as LangChain tools the LangGraph agent can bind and call.
"""
from __future__ import annotations

import config
from langchain_mcp_adapters.client import MultiServerMCPClient


def build_mcp_client() -> MultiServerMCPClient:
    return MultiServerMCPClient(
        {
            "infra": {
                "transport": "streamable_http",
                "url": config.MCP_INFRA_URL,
            },
            "cicd": {
                "transport": "streamable_http",
                "url": config.CICD_MCP_URL,
            },
        }
    )


async def load_tools():
    """Fetch the Infra server's tools as LangChain tools."""
    client = build_mcp_client()
    return await client.get_tools()
