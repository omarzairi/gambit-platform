from __future__ import annotations

import re

from api.app import STATIC_DIR, app
from fastapi.testclient import TestClient


def test_index_and_every_asset_it_references_are_served():
    with TestClient(app) as client:
        page = client.get("/")
        assert page.status_code == 200
        assets = re.findall(r'(?:src|href)="(/static/[^"]+)"', page.text)
        assert len(assets) >= 10
        for asset in assets:
            assert client.get(asset).status_code == 200


def test_modules_are_served_as_javascript_on_every_os():
    with TestClient(app) as client:
        response = client.get("/static/js/app.js")
    assert response.headers["content-type"].startswith("text/javascript")


def test_ui_never_inserts_untrusted_output_as_html():
    scripts = list((STATIC_DIR / "js").glob("*.js"))
    assert len(scripts) >= 8
    for script in scripts:
        source = script.read_text(encoding="utf-8")
        assert not re.search(r"innerHTML|outerHTML|insertAdjacentHTML|document\.write", source), script


def test_page_loads_nothing_from_third_parties():
    page = (STATIC_DIR / "index.html").read_text(encoding="utf-8")
    assert not re.search(r'(?:src|<link[^>]*href)="https?:', page)
    for sheet in (STATIC_DIR / "css").glob("*.css"):
        assert "http" not in sheet.read_text(encoding="utf-8"), sheet
