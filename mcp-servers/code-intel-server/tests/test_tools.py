from __future__ import annotations

import json

import config
import tools


def test_analyze_repo_returns_json_report_and_audits(tmp_path, monkeypatch):
    (tmp_path / "bad.py").write_text("def run(x):\n    return eval(x)\n", encoding="utf-8")
    monkeypatch.setattr(config, "TARGET_REPO_DIR", tmp_path)
    logged = []
    monkeypatch.setattr(tools, "record", lambda *a, **k: logged.append(a))
    out = tools.run_analyze_repo(path=".", query="security", top_k=10)
    payload = json.loads(out)
    assert payload["summary"]["total"] >= 1
    assert any(f["category"] == "security" for f in payload["findings"])
    assert logged and logged[0][2] == "ok"


def test_analyze_repo_rejects_path_traversal(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "TARGET_REPO_DIR", tmp_path)
    monkeypatch.setattr(tools, "record", lambda *a, **k: None)
    out = tools.run_analyze_repo(path="../../etc")
    assert out.startswith("[analyze_repo] error:")


def test_analyze_repo_rejects_non_directory(tmp_path, monkeypatch):
    (tmp_path / "f.py").write_text("x = 1\n", encoding="utf-8")
    monkeypatch.setattr(config, "TARGET_REPO_DIR", tmp_path)
    monkeypatch.setattr(tools, "record", lambda *a, **k: None)
    out = tools.run_analyze_repo(path="f.py")
    assert out.startswith("[analyze_repo] error:")


def test_analyze_repo_engine_error_is_reported_and_audited(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "TARGET_REPO_DIR", tmp_path)
    logged = []
    monkeypatch.setattr(tools, "record", lambda *a, **k: logged.append(a))

    def boom(*a, **k):
        raise RuntimeError("kaboom")

    monkeypatch.setattr(tools.code_intel, "analyze_repo", boom)
    out = tools.run_analyze_repo(path=".")
    assert out.startswith("[analyze_repo] error:")
    assert logged and logged[0][2] == "error"


def test_analyze_diff_returns_report(monkeypatch):
    monkeypatch.setattr(tools, "record", lambda *a, **k: None)
    diff = "--- a/s.py\n+++ b/s.py\n@@ -1 +1,2 @@\n x=1\n+y = eval(z)\n"
    payload = json.loads(tools.run_analyze_diff(diff=diff))
    assert payload["summary"]["total"] == 1
    assert payload["findings"][0]["category"] == "security"


def test_analyze_diff_error_is_audited(monkeypatch):
    monkeypatch.setattr(tools, "record", lambda *a, **k: None)

    def boom(*a, **k):
        raise RuntimeError("kaboom")

    monkeypatch.setattr(tools.code_intel, "analyze_diff", boom)
    out = tools.run_analyze_diff(diff="whatever")
    assert out.startswith("[analyze_diff] error:")


def test_get_refactor_suggestion_returns_json_report(tmp_path, monkeypatch):
    (tmp_path / "svc.py").write_text("def run():\n    return 1\n", encoding="utf-8")
    monkeypatch.setattr(config, "TARGET_REPO_DIR", tmp_path)
    monkeypatch.setattr(tools, "record", lambda *a, **k: None)
    monkeypatch.setattr(tools.code_intel, "get_refactor_suggestion", lambda p, s=None: [])
    payload = json.loads(tools.run_get_refactor_suggestion(path="svc.py"))
    assert payload["summary"]["total"] == 0


def test_get_refactor_suggestion_rejects_path_traversal(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "TARGET_REPO_DIR", tmp_path)
    monkeypatch.setattr(tools, "record", lambda *a, **k: None)
    out = tools.run_get_refactor_suggestion(path="../../etc/passwd")
    assert out.startswith("[get_refactor_suggestion] error:")


def test_get_refactor_suggestion_rejects_a_directory(tmp_path, monkeypatch):
    """resolve_repo_path_file must demand a FILE — resolve_repo_path demands a dir."""
    (tmp_path / "pkg").mkdir()
    monkeypatch.setattr(config, "TARGET_REPO_DIR", tmp_path)
    monkeypatch.setattr(tools, "record", lambda *a, **k: None)
    assert tools.run_get_refactor_suggestion(path="pkg").startswith("[get_refactor_suggestion] error:")
