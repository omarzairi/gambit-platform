"""The served tool list, captured at the moment the server starts.

`mcp.run()` blocks, so a tool registered below the `__main__` block is never
served even though a plain `import server` shows it. Running the module as
`__main__` with `run` stubbed out is what reproduces that.
"""
from __future__ import annotations

import asyncio
import runpy
from pathlib import Path

import pytest

fastmcp = pytest.importorskip("mcp.server.fastmcp", reason="mcp needs Python 3.10+")

SERVER = Path(__file__).resolve().parents[1] / "server.py"


def test_every_tool_is_registered_before_the_server_starts(monkeypatch):
    served = []

    def fake_run(self, transport):
        served.extend(t.name for t in asyncio.run(self.list_tools()))

    monkeypatch.setattr(fastmcp.FastMCP, "run", fake_run)
    runpy.run_path(str(SERVER), run_name="__main__")

    assert set(served) == {"analyze_repo", "analyze_diff", "get_refactor_suggestion"}
