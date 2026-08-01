from __future__ import annotations

import json
import subprocess

from code_intel import linters
from code_intel.models import Category, Severity

PYLINT_JSON = json.dumps([
    {"type": "error", "message-id": "E1101", "path": "svc.py", "line": 12,
     "symbol": "no-member", "message": "Instance has no member 'foo'", "obj": "run"},
    {"type": "warning", "message-id": "W0702", "path": "svc.py", "line": 20,
     "symbol": "bare-except", "message": "No exception type(s) specified", "obj": ""},
    {"type": "convention", "message-id": "C0116", "path": "svc.py", "line": 3,
     "symbol": "missing-function-docstring", "message": "Missing docstring", "obj": "f"},
    {"type": "refactor", "message-id": "R0914", "path": "svc.py", "line": 30,
     "symbol": "too-many-locals", "message": "Too many locals", "obj": "run"},
])


def _stub(monkeypatch, returncode=0, stdout="", stderr="", record=None):
    def fake(argv, cwd, timeout):
        if record is not None:
            record.append((argv, cwd, timeout))
        return returncode, stdout, stderr
    monkeypatch.setattr(linters, "_run_process", fake)


def test_pylint_maps_severities(monkeypatch):
    _stub(monkeypatch, stdout=PYLINT_JSON)
    result = linters.PylintLinter().run(["svc.py"], ".")
    assert result.available
    by_line = {f.line: f for f in result.findings}
    assert by_line[12].severity == Severity.HIGH      # E -> blocks
    assert by_line[20].severity == Severity.MEDIUM    # W
    assert by_line[3].severity == Severity.LOW        # C
    assert by_line[30].severity == Severity.LOW       # R


def test_pylint_maps_categories(monkeypatch):
    _stub(monkeypatch, stdout=PYLINT_JSON)
    by_line = {f.line: f for f in linters.PylintLinter().run(["svc.py"], ".").findings}
    assert by_line[20].category == Category.ERROR_HANDLING   # W0702 explicit
    assert by_line[3].category == Category.MAINTAINABILITY   # C* fallback
    assert by_line[30].category == Category.MAINTAINABILITY  # R* fallback
    assert by_line[12].category == Category.CORRECTNESS      # unlisted default


def test_pylint_tags_source(monkeypatch):
    _stub(monkeypatch, stdout=PYLINT_JSON)
    assert {f.source for f in linters.PylintLinter().run(["svc.py"], ".").findings} == {"pylint"}


def test_nonzero_exit_is_not_failure(monkeypatch):
    """Pylint returns a BITMASK: non-zero just means it found messages."""
    _stub(monkeypatch, returncode=20, stdout=PYLINT_JSON)
    result = linters.PylintLinter().run(["svc.py"], ".")
    assert result.available
    assert len(result.findings) == 4


def test_unparseable_output_is_unavailable_not_a_crash(monkeypatch):
    _stub(monkeypatch, returncode=1, stdout="Traceback (most recent call last):", stderr="boom")
    result = linters.PylintLinter().run(["svc.py"], ".")
    assert not result.available
    assert result.findings == ()
    assert "pylint" in result.note


def test_missing_tool_is_unavailable_not_a_crash(monkeypatch):
    def boom(argv, cwd, timeout):
        raise OSError("No such file or directory: 'python'")
    monkeypatch.setattr(linters, "_run_process", boom)
    result = linters.PylintLinter().run(["svc.py"], ".")
    assert not result.available
    assert result.findings == ()


def test_timeout_is_unavailable_not_a_crash(monkeypatch):
    def slow(argv, cwd, timeout):
        raise subprocess.TimeoutExpired(cmd="pylint", timeout=timeout)
    monkeypatch.setattr(linters, "_run_process", slow)
    result = linters.PylintLinter().run(["svc.py"], ".")
    assert not result.available
    assert "timed out" in result.note


def test_pylint_invocation_is_an_argument_list_with_no_cache(monkeypatch):
    """Paths come from an untrusted diff — never a shell string."""
    record = []
    _stub(monkeypatch, stdout="[]", record=record)
    linters.PylintLinter().run(["svc.py"], ".")
    argv = record[0][0]
    assert isinstance(argv, list)
    assert "--output-format=json" in argv
    assert "--persistent=no" in argv
    assert argv[-1] == "svc.py"


def test_applies_to_dispatches_by_extension():
    pylint = linters.PylintLinter()
    assert pylint.applies_to("a/b.py")
    assert not pylint.applies_to("a/b.ts")


def test_empty_file_list_skips_the_subprocess(monkeypatch):
    def boom(argv, cwd, timeout):
        raise AssertionError("must not run a process for zero files")
    monkeypatch.setattr(linters, "_run_process", boom)
    assert linters.PylintLinter().run([], ".").available


def test_lint_files_caps_and_notes_truncation(monkeypatch):
    _stub(monkeypatch, stdout="[]")
    files = [f"f{i}.py" for i in range(linters.MAX_FILES + 5)]
    _findings, notes = linters.lint_files(files, ".")
    assert any(str(linters.MAX_FILES) in n for n in notes)


def test_lint_files_returns_notes_from_unavailable_linters(monkeypatch):
    _stub(monkeypatch, returncode=1, stdout="not json")
    _findings, notes = linters.lint_files(["svc.py"], ".")
    assert notes and "pylint" in notes[0]
