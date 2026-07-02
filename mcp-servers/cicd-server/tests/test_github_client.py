from __future__ import annotations

import config
import github_client as gh
import httpx


class _Resp:
    def __init__(self, status_code=200, json_data=None, text=""):
        self.status_code = status_code
        self._json = json_data or {}
        self.text = text

    def json(self):
        return self._json

    def raise_for_status(self):
        if self.status_code >= 400:
            raise httpx.HTTPStatusError("err", request=None, response=None)


def _cfg(monkeypatch):
    monkeypatch.setattr(config, "GITHUB_TOKEN", "tok")
    monkeypatch.setattr(config, "GITHUB_REPO", "omarzairi/gambit-platform")


def test_trigger_pipeline_success(monkeypatch):
    _cfg(monkeypatch)
    seen = {}

    def fake_post(url, headers, json, timeout):
        seen["url"] = url
        seen["json"] = json
        seen["auth"] = headers["Authorization"]
        return _Resp(status_code=204)

    monkeypatch.setattr(httpx, "post", fake_post)
    out = gh.trigger_pipeline("ci.yml", "main")
    assert out["ok"] is True
    assert out["status_code"] == 204
    assert "ci.yml/dispatches" in seen["url"]
    assert seen["json"] == {"ref": "main"}
    assert seen["auth"] == "Bearer tok"


def test_trigger_pipeline_failure(monkeypatch):
    _cfg(monkeypatch)
    monkeypatch.setattr(httpx, "post", lambda *a, **k: _Resp(status_code=404, text="not found"))
    out = gh.trigger_pipeline("nope.yml")
    assert out["ok"] is False
    assert out["status_code"] == 404


def test_get_pipeline_status_latest(monkeypatch):
    _cfg(monkeypatch)

    def fake_get(url, headers, timeout):
        return _Resp(json_data={"workflow_runs": [
            {"id": 42, "name": "CI", "status": "completed", "conclusion": "success",
             "html_url": "http://x", "head_branch": "main"}
        ]})

    monkeypatch.setattr(httpx, "get", fake_get)
    out = gh.get_pipeline_status()
    assert out["ok"] is True
    assert out["runs"][0]["id"] == 42
    assert out["runs"][0]["conclusion"] == "success"


def test_get_scan_report_latest(monkeypatch):
    _cfg(monkeypatch)

    def fake_get(url, headers, timeout):
        if url.endswith("/actions/runs?per_page=1"):
            return _Resp(json_data={"workflow_runs": [{"id": 7}]})
        if url.endswith("/actions/runs/7/jobs"):
            return _Resp(json_data={"jobs": [
                {"name": "deps", "status": "completed", "conclusion": "failure"},
                {"name": "secrets", "status": "completed", "conclusion": "success"},
            ]})
        if url.endswith("/actions/runs/7/artifacts"):
            return _Resp(json_data={"artifacts": [
                {"name": "sbom-agent-core.spdx.json", "archive_download_url": "http://a"}
            ]})
        raise AssertionError(f"unexpected url {url}")

    monkeypatch.setattr(httpx, "get", fake_get)
    out = gh.get_scan_report()
    assert out["ok"] is True
    assert out["run_id"] == 7
    assert any(j["conclusion"] == "failure" for j in out["jobs"])
    assert out["artifacts"][0]["name"].startswith("sbom-")


def test_trigger_pipeline_request_error(monkeypatch):
    _cfg(monkeypatch)

    def boom(*a, **k):
        raise httpx.HTTPError("network down")

    monkeypatch.setattr(httpx, "post", boom)
    out = gh.trigger_pipeline("ci.yml")
    assert out["ok"] is False
    assert out["status_code"] == 0
    assert out["message"].startswith("request failed")


def test_get_pipeline_status_specific_run_id(monkeypatch):
    _cfg(monkeypatch)

    def fake_get(url, headers, timeout):
        assert url.endswith("/actions/runs/42")  # specific run, not the latest lookup
        return _Resp(json_data={"id": 42, "name": "CI", "status": "completed",
                                "conclusion": "success", "html_url": "http://x",
                                "head_branch": "main"})

    monkeypatch.setattr(httpx, "get", fake_get)
    out = gh.get_pipeline_status(42)
    assert out["ok"] is True
    assert out["runs"][0]["id"] == 42


def test_get_pipeline_status_http_error(monkeypatch):
    _cfg(monkeypatch)
    monkeypatch.setattr(httpx, "get", lambda *a, **k: _Resp(status_code=500))
    out = gh.get_pipeline_status()
    assert out["ok"] is False
    assert out["status_code"] == 0
    assert out["runs"] == []


def test_get_scan_report_specific_run_id(monkeypatch):
    _cfg(monkeypatch)

    def fake_get(url, headers, timeout):
        assert "per_page=1" not in url  # a given run_id skips the latest lookup
        if url.endswith("/actions/runs/99/jobs"):
            return _Resp(json_data={"jobs": [
                {"name": "deps", "status": "completed", "conclusion": "success"}
            ]})
        if url.endswith("/actions/runs/99/artifacts"):
            return _Resp(json_data={"artifacts": []})
        raise AssertionError(f"unexpected url {url}")

    monkeypatch.setattr(httpx, "get", fake_get)
    out = gh.get_scan_report(99)
    assert out["ok"] is True
    assert out["run_id"] == 99
    assert out["jobs"][0]["name"] == "deps"


def test_get_scan_report_no_runs(monkeypatch):
    _cfg(monkeypatch)
    monkeypatch.setattr(httpx, "get", lambda *a, **k: _Resp(json_data={"workflow_runs": []}))
    out = gh.get_scan_report()
    assert out["ok"] is True
    assert out["run_id"] is None
    assert out["jobs"] == [] and out["artifacts"] == []


def test_get_scan_report_request_error(monkeypatch):
    _cfg(monkeypatch)

    def boom(*a, **k):
        raise httpx.HTTPError("network down")

    monkeypatch.setattr(httpx, "get", boom)
    out = gh.get_scan_report()
    assert out["ok"] is False
    assert out["status_code"] == 0
