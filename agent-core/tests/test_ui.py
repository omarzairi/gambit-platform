from __future__ import annotations

import re

from api.app import STATIC_DIR, app
from fastapi.testclient import TestClient


def test_index_and_every_asset_it_references_are_served():
    with TestClient(app) as client:
        page = client.get("/")
        assert page.status_code == 200
        assets = re.findall(r'(?:src|href)="(/static/[^"]+)"', page.text)
        assert len(assets) == 2
        for asset in assets:
            assert client.get(asset).status_code == 200


def test_ui_never_inserts_untrusted_output_as_html():
    script = (STATIC_DIR / "app.js").read_text(encoding="utf-8")
    assert not re.search(r"innerHTML|outerHTML|insertAdjacentHTML|document\.write", script)
