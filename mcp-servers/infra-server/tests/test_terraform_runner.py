import subprocess

import terraform_runner as tf


class _FakeProc:
    def __init__(self, returncode=0, stdout="ok", stderr=""):
        self.returncode = returncode
        self.stdout = stdout
        self.stderr = stderr


def test_plan_passes_terraform_args_cwd_and_env(monkeypatch, tmp_path):
    captured = {}

    def fake_run(args, cwd, env, capture_output, text):
        captured.update(args=args, cwd=cwd, env=env)
        return _FakeProc()

    monkeypatch.setenv("ARM_SUBSCRIPTION_ID", "sub-123")
    monkeypatch.setattr(subprocess, "run", fake_run)

    res = tf.plan(tmp_path)

    assert res.returncode == 0
    assert captured["args"][0] == "terraform"
    assert "plan" in captured["args"]
    assert captured["cwd"] == str(tmp_path)
    # ARM_* credentials from the environment are forwarded to terraform.
    assert captured["env"].get("ARM_SUBSCRIPTION_ID") == "sub-123"


def test_missing_terraform_cli_is_handled(monkeypatch, tmp_path):
    def boom(*args, **kwargs):
        raise FileNotFoundError()

    monkeypatch.setattr(subprocess, "run", boom)
    res = tf.plan(tmp_path)
    assert res.returncode == 127
    assert "not found" in res.stderr.lower()


def test_state_show_lists_when_no_address(monkeypatch, tmp_path):
    captured = {}

    def fake_run(args, cwd, env, capture_output, text):
        captured["args"] = args
        return _FakeProc(stdout="module.aks.azurerm_kubernetes_cluster.this")

    monkeypatch.setattr(subprocess, "run", fake_run)
    tf.state_show(tmp_path, "")
    assert captured["args"][:2] == ["terraform", "state"]
    assert "list" in captured["args"]
