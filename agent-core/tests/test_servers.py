from __future__ import annotations

import asyncio

import config
from api import servers
from mcp_client.client import build_mcp_client


def test_reports_which_servers_accept_connections(monkeypatch):
    async def go():
        listener = await asyncio.start_server(lambda r, w: w.close(), "127.0.0.1", 0)
        port = listener.sockets[0].getsockname()[1]
        monkeypatch.setattr(servers, "_targets", lambda: {
            "up": f"http://127.0.0.1:{port}/mcp", "down": "http://127.0.0.1:1/mcp"})
        async with listener:
            return await servers.server_status()

    assert asyncio.run(go()) == {"up": True, "down": False}


def test_covers_every_server_the_agent_uses():
    assert set(servers._targets()) == set(build_mcp_client().connections)
    assert config.MCP_INFRA_URL in servers._targets().values()
