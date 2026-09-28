from __future__ import annotations

import json

import audit
import config


def test_record_writes_one_json_line_per_call(tmp_path, monkeypatch):
    log = tmp_path / "audit.log"
    monkeypatch.setattr(config, "AUDIT_LOG_PATH", log)
    audit.record("query_metrics", {"promql": "up"}, "ok", 200)
    audit.record("get_alerts", {}, "error", 0)
    lines = log.read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 2
    first = json.loads(lines[0])
    assert first["tool"] == "query_metrics"
    assert first["status"] == "ok"
    assert first["returncode"] == 200
    assert "timestamp" in first
