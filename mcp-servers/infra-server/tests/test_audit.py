import json

import audit
import config


def test_record_writes_one_json_line_per_call(tmp_path, monkeypatch):
    log = tmp_path / "audit.log"
    monkeypatch.setattr(config, "AUDIT_LOG_PATH", log)

    audit.record("terraform_plan", {"environment": "dev"}, "ok", 0)
    audit.record("terraform_apply", {"environment": "dev"}, "error", 1)

    lines = log.read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 2

    first = json.loads(lines[0])
    assert first["tool"] == "terraform_plan"
    assert first["status"] == "ok"
    assert first["returncode"] == 0
    assert first["params"] == {"environment": "dev"}
    assert "timestamp" in first  # ISO-8601 UTC


def test_record_never_raises_on_bad_path(monkeypatch, tmp_path):
    # A path whose parent cannot be created should not raise into the caller.
    bad = tmp_path / "afile"
    bad.write_text("x")
    monkeypatch.setattr(config, "AUDIT_LOG_PATH", bad / "nested" / "audit.log")
    audit.record("terraform_plan", {"environment": "dev"}, "ok", 0)  # must not raise
