from __future__ import annotations

import json

import audit
import config


def test_record_writes_one_json_line_per_call(tmp_path, monkeypatch):
    log = tmp_path / "audit.log"
    monkeypatch.setattr(config, "AUDIT_LOG_PATH", log)
    audit.record("analyze_repo", {"path": "."}, "ok")
    audit.record("analyze_diff", {}, "error")
    lines = log.read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 2
    first = json.loads(lines[0])
    assert first["tool"] == "analyze_repo"
    assert first["status"] == "ok"
    assert "timestamp" in first


def test_record_swallows_unwritable_log_path(tmp_path, monkeypatch, capsys):
    """An unwritable audit log must never break the tool call it is logging."""
    blocker = tmp_path / "not-a-dir"
    blocker.write_text("i am a file", encoding="utf-8")
    monkeypatch.setattr(config, "AUDIT_LOG_PATH", blocker / "audit.log")
    audit.record("analyze_repo", {"path": "."}, "ok")  # must not raise
    assert "failed to write entry for analyze_repo" in capsys.readouterr().err
