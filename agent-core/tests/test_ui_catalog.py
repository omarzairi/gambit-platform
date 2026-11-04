"""The UI catalogue must keep up with the tools the servers actually expose."""
from __future__ import annotations

import re
from pathlib import Path

from api.app import STATIC_DIR
from api.servers import _targets

ROOT = Path(__file__).resolve().parents[2]
CATALOG = (STATIC_DIR / "js" / "catalog.js").read_text(encoding="utf-8")


def test_every_mcp_tool_has_a_label():
    served = set()
    for server in (ROOT / "mcp-servers").glob("*/server.py"):
        served |= set(re.findall(r"@mcp\.tool\(\)\ndef (\w+)", server.read_text(encoding="utf-8")))
    labelled = set(re.findall(r"^  (\w+): \{ server:", CATALOG, re.M))
    assert len(served) == 13
    assert labelled == served


def test_server_names_match_the_status_endpoint():
    assert set(re.findall(r"^  (\w+): \{ name:", CATALOG, re.M)) == set(_targets())


def test_logos_and_card_art_exist():
    for name in re.findall(r'logo: "([\w-]+)"', CATALOG):
        assert (STATIC_DIR / "brand" / f"{name}.svg").is_file()
    for name in re.findall(r'art: "([\w-]+)"', CATALOG):
        assert (STATIC_DIR / "cards" / f"{name}.webp").is_file()
