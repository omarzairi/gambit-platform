from __future__ import annotations

import json
import subprocess

import pytest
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


ESLINT_JSON = json.dumps([
    {"filePath": "/repo/src/app.ts", "messages": [
        {"ruleId": "no-eval", "severity": 2, "line": 4, "message": "eval can be harmful"},
        {"ruleId": "no-unused-vars", "severity": 1, "line": 9, "message": "'x' is unused"},
        {"ruleId": "no-empty", "severity": 2, "line": 12, "message": "Empty block"},
    ]},
])


def test_eslint_maps_severity_and_category(monkeypatch, tmp_path):
    cfg = tmp_path / "eslint.config.mjs"
    cfg.write_text("export default [];\n", encoding="utf-8")
    monkeypatch.setattr(linters, "ESLINT_CONFIG", cfg)
    monkeypatch.setattr(linters, "_eslint_available", lambda: True)
    _stub(monkeypatch, returncode=1, stdout=ESLINT_JSON)
    result = linters.EslintLinter().run(["src/app.ts"], "/repo")
    assert result.available
    by_line = {f.line: f for f in result.findings}
    assert by_line[4].severity == Severity.HIGH        # sev 2 -> blocks
    assert by_line[4].category == Category.SECURITY    # no-eval explicit
    assert by_line[9].severity == Severity.LOW         # sev 1
    assert by_line[12].category == Category.ERROR_HANDLING
    assert {f.source for f in result.findings} == {"eslint"}


def test_eslint_paths_are_repo_relative_posix(monkeypatch, tmp_path):
    cfg = tmp_path / "eslint.config.mjs"
    cfg.write_text("export default [];\n", encoding="utf-8")
    monkeypatch.setattr(linters, "ESLINT_CONFIG", cfg)
    monkeypatch.setattr(linters, "_eslint_available", lambda: True)
    _stub(monkeypatch, stdout=ESLINT_JSON)
    files = {f.file for f in linters.EslintLinter().run(["src/app.ts"], "/repo").findings}
    assert files == {"src/app.ts"}


def test_eslint_uses_our_config_and_refuses_lookup(monkeypatch, tmp_path):
    """--no-config-lookup is what enforces 'our config, not theirs'. Without it
    eslint resolves the target repo's config AND its plugins."""
    cfg = tmp_path / "eslint.config.mjs"
    cfg.write_text("export default [];\n", encoding="utf-8")
    monkeypatch.setattr(linters, "ESLINT_CONFIG", cfg)
    monkeypatch.setattr(linters, "_eslint_available", lambda: True)
    record = []
    _stub(monkeypatch, stdout="[]", record=record)
    linters.EslintLinter().run(["src/app.ts"], "/repo")
    argv = record[0][0]
    assert "--no-config-lookup" in argv
    assert argv[argv.index("--config") + 1] == str(linters.ESLINT_CONFIG)


def test_eslint_missing_binary_is_unavailable(monkeypatch):
    monkeypatch.setattr(linters, "_eslint_available", lambda: False)
    result = linters.EslintLinter().run(["src/app.ts"], "/repo")
    assert not result.available
    assert "not installed" in result.note


def test_eslint_missing_bundled_config_is_unavailable(monkeypatch, tmp_path):
    """The silent failure mode: package-data omitted, so the config never ships."""
    monkeypatch.setattr(linters, "_eslint_available", lambda: True)
    monkeypatch.setattr(linters, "ESLINT_CONFIG", tmp_path / "definitely-absent.mjs")
    result = linters.EslintLinter().run(["src/app.ts"], "/repo")
    assert not result.available
    assert "config" in result.note


def test_eslint_applies_to_js_family_only():
    eslint = linters.EslintLinter()
    for good in ("a.js", "a.jsx", "a.ts", "a.tsx", "a.mjs", "a.cjs"):
        assert eslint.applies_to(good)
    assert not eslint.applies_to("a.py")


def test_get_linters_includes_both():
    assert {linter.name for linter in linters.get_linters()} == {"pylint", "eslint"}


def test_lint_files_dispatches_each_file_to_its_own_linter(monkeypatch, tmp_path):
    cfg = tmp_path / "eslint.config.mjs"
    cfg.write_text("export default [];\n", encoding="utf-8")
    monkeypatch.setattr(linters, "ESLINT_CONFIG", cfg)
    monkeypatch.setattr(linters, "_eslint_available", lambda: True)
    record = []
    _stub(monkeypatch, stdout="[]", record=record)
    linters.lint_files(["a.py", "b.ts"], ".")
    sent = [argv for argv, _cwd, _timeout in record]
    assert any("a.py" in argv and "b.ts" not in argv for argv in sent)
    assert any("b.ts" in argv and "a.py" not in argv for argv in sent)


def test_pylint_empty_stdout_is_unavailable_not_a_clean_run(monkeypatch):
    """A missing pylint exits non-zero with EMPTY stdout. Coercing that to [] would
    report 'ran fine, found nothing' and suppress the availability note — the exact
    silent degradation the note exists to prevent. A real run always emits at least [].
    """
    _stub(monkeypatch, returncode=1, stdout="", stderr="No module named pylint")
    result = linters.PylintLinter().run(["svc.py"], ".")
    assert not result.available
    assert "pylint" in result.note


def test_eslint_empty_stdout_is_unavailable_not_a_clean_run(monkeypatch, tmp_path):
    cfg = tmp_path / "eslint.config.mjs"
    cfg.write_text("export default [];\n", encoding="utf-8")
    monkeypatch.setattr(linters, "ESLINT_CONFIG", cfg)
    monkeypatch.setattr(linters, "_eslint_available", lambda: True)
    _stub(monkeypatch, returncode=2, stdout="", stderr="Cannot find module")
    result = linters.EslintLinter().run(["a.ts"], ".")
    assert not result.available
    assert "eslint" in result.note


def test_lint_files_surfaces_the_missing_tool_note(monkeypatch):
    """End-to-end: the note must reach the caller, since the CLI renders it in the PR."""
    _stub(monkeypatch, returncode=1, stdout="", stderr="No module named pylint")
    _findings, notes = linters.lint_files(["svc.py"], ".")
    assert notes and "pylint" in notes[0]


def test_zero_findings_from_a_real_run_is_still_available(monkeypatch):
    """The guard must not misread a genuine clean run: pylint emits '[]', not ''."""
    _stub(monkeypatch, returncode=0, stdout="[]")
    result = linters.PylintLinter().run(["svc.py"], ".")
    assert result.available
    assert result.findings == ()
    assert result.note == ""


def test_uninstalled_dependencies_are_not_reported(tmp_path):
    """Runs real pylint: a missing third-party package says nothing about the code."""
    pytest.importorskip("pylint")
    (tmp_path / "m.py").write_text(
        "import not_installed_anywhere\n\nprint(not_installed_anywhere, undefined_name)\n",
        encoding="utf-8",
    )
    result = linters.PylintLinter().run(["m.py"], tmp_path)
    explanations = " ".join(f.explanation for f in result.findings)
    assert result.available
    assert "undefined-variable" in explanations  # real errors still surface
    assert "import-error" not in explanations


def test_same_named_modules_in_different_components_do_not_collide(tmp_path):
    """Runs real pylint over a monorepo where two components each have config.py."""
    pytest.importorskip("pylint")
    for name, setting in (("a", "ALPHA"), ("b", "BETA")):
        (tmp_path / name).mkdir()
        (tmp_path / name / "config.py").write_text(f"{setting} = 1\n", encoding="utf-8")
        (tmp_path / name / "main.py").write_text(
            f"import config\n\nprint(config.{setting})\n", encoding="utf-8"
        )
    files = ["a/config.py", "a/main.py", "b/config.py", "b/main.py"]
    result = linters.PylintLinter().run(files, tmp_path)
    assert result.available
    assert not [f for f in result.findings if "no-member" in f.explanation]


def test_package_modules_are_grouped_under_the_package_parent(tmp_path):
    (tmp_path / "svc" / "api").mkdir(parents=True)
    (tmp_path / "svc" / "api" / "__init__.py").touch()
    assert linters._import_root("svc/api/app.py", tmp_path) == "svc"
    assert linters._import_root("svc/config.py", tmp_path) == "svc"
    assert linters._import_root("top.py", tmp_path) == "."
