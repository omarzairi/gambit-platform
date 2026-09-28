"""Wrappers around external static analyzers (Pylint, ESLint).

Everything subprocess- and output-format-specific lives here; analysis.py only
composes. Each linter is OPTIONAL at runtime: a missing tool yields a note, never
an exception and never a failed gate — local dev is Python 3.9 with neither tool
installed, so every test stubs `_run_process` rather than requiring them.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path

from .models import Category, Finding, Severity

TIMEOUT_SECONDS = 60
MAX_FILES = 200
PY_EXTENSIONS = (".py",)
JS_EXTENSIONS = (".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs")

_PYLINT_SEVERITY = {
    "e": Severity.HIGH,
    "f": Severity.HIGH,
    "w": Severity.MEDIUM,
    "c": Severity.LOW,
    "r": Severity.LOW,
}

# Explicit ids win; then R*/C* fall back to MAINTAINABILITY; then CORRECTNESS.
# Category is advisory metadata only — severity drives gating — so an imperfect
# mapping here can never change a merge decision.
_PYLINT_CATEGORY = {
    "W0702": Category.ERROR_HANDLING,
    "W0703": Category.ERROR_HANDLING,
    "E0704": Category.ERROR_HANDLING,
    "W0706": Category.ERROR_HANDLING,
    "W1514": Category.PERFORMANCE,
    "R1732": Category.PERFORMANCE,
}

_ESLINT_CATEGORY = {
    "no-eval": Category.SECURITY,
    "no-implied-eval": Category.SECURITY,
    "no-new-func": Category.SECURITY,
    "no-empty": Category.ERROR_HANDLING,
    "no-unsafe-finally": Category.ERROR_HANDLING,
}

# Ships inside the package. pyproject's [tool.setuptools.package-data] must list
# it — packages.find only collects modules, so without that stanza the file is
# absent from an installed copy and eslint silently never runs.
ESLINT_CONFIG = Path(__file__).parent / "eslint.config.mjs"


@dataclass(frozen=True)
class LinterResult:
    findings: tuple
    available: bool
    note: str = ""


def _run_process(argv, cwd, timeout):
    """The process boundary. Tests replace this, so no test needs the real tools."""
    proc = subprocess.run(
        argv, cwd=str(cwd), capture_output=True, text=True, timeout=timeout, check=False
    )
    return proc.returncode, proc.stdout, proc.stderr


def _first_line(*candidates) -> str:
    for text in candidates:
        if text and text.strip():
            return text.strip().splitlines()[0][:200]
    return "no output"


def _import_root(path: str, root) -> str:
    """The directory `path`'s top-level imports resolve from: its nearest
    ancestor that is not itself a package."""
    parent = Path(path).parent
    while parent != parent.parent and (Path(root) / parent / "__init__.py").is_file():
        parent = parent.parent
    return parent.as_posix()


class PylintLinter:
    """Pylint over .py files, emitting JSON."""

    name = "pylint"

    def applies_to(self, path: str) -> bool:
        return path.endswith(PY_EXTENSIONS)

    def run(self, files: list, root) -> LinterResult:
        """Lint each import root in its own process.

        One pylint process caches modules by name, so in a monorepo where several
        components have a config.py, all but one are checked against the wrong
        file and report members that exist as missing.
        """
        groups: dict = {}
        for path in files:
            groups.setdefault(_import_root(path, root), []).append(path)
        deadline = time.monotonic() + TIMEOUT_SECONDS
        findings: list = []
        for group in groups.values():
            result = self._run_group(group, root, max(1.0, deadline - time.monotonic()))
            findings.extend(result.findings)
            if not result.available:
                return LinterResult(tuple(findings), False, result.note)
        return LinterResult(tuple(findings), True)

    def _run_group(self, files: list, root, timeout: float) -> LinterResult:
        argv = [
            sys.executable, "-m", "pylint",
            "--output-format=json", "--score=n", "--persistent=no",
            # The analyzed project's dependencies are not installed here, so every
            # third-party import would be reported as a high-severity error.
            "--disable=import-error",
        ]
        argv.extend(files)
        try:
            _rc, stdout, stderr = _run_process(argv, root, timeout)
        except subprocess.TimeoutExpired:
            return LinterResult((), False, f"pylint timed out after {TIMEOUT_SECONDS}s")
        except OSError as exc:
            return LinterResult((), False, f"pylint could not be started: {exc}")
        # Exit status is deliberately ignored: pylint returns a bitmask, so
        # non-zero merely means it emitted messages. Treating that as failure
        # would discard every real result.
        # Empty stdout means the tool never ran (e.g. the module is absent):
        # a real run always emits at least "[]". Coercing it to [] here would
        # report "ran fine, found nothing" and suppress the availability note,
        # which is the silent-degradation failure this whole seam exists to avoid.
        if not stdout.strip():
            return LinterResult(
                (), False, f"pylint produced no output: {_first_line(stderr)}"
            )
        try:
            raw = json.loads(stdout or "[]")
        except json.JSONDecodeError:
            return LinterResult(
                (), False, f"pylint output was not JSON: {_first_line(stderr, stdout)}"
            )
        return LinterResult(tuple(_pylint_findings(raw)), True)


def _pylint_findings(raw):
    for item in raw:
        try:
            msg_id = str(item["message-id"])
            path = str(item["path"]).replace(os.sep, "/")
            line = int(item.get("line", 0) or 0)
        except (KeyError, TypeError, ValueError):
            continue
        prefix = msg_id[:1].lower()
        category = _PYLINT_CATEGORY.get(msg_id.upper())
        if category is None:
            category = (
                Category.MAINTAINABILITY if prefix in ("r", "c") else Category.CORRECTNESS
            )
        symbol = item.get("symbol") or msg_id
        yield Finding(
            file=path,
            line=line,
            severity=_PYLINT_SEVERITY.get(prefix, Severity.LOW),
            category=category,
            explanation=f"{item.get('message', '')} ({symbol})",
            source="pylint",
        )


def _eslint_available() -> bool:
    return shutil.which("eslint") is not None


class EslintLinter:
    """ESLint over the JS/TS family, against OUR bundled flat config."""

    name = "eslint"

    def applies_to(self, path: str) -> bool:
        return path.endswith(JS_EXTENSIONS)

    def run(self, files: list, root) -> LinterResult:
        if not files:
            return LinterResult((), True)
        if not _eslint_available():
            return LinterResult(
                (), False, "eslint is not installed; JS/TS files were not linted"
            )
        if not ESLINT_CONFIG.is_file():
            return LinterResult(
                (), False,
                f"bundled eslint config is missing at {ESLINT_CONFIG}; JS/TS files were not linted",
            )
        argv = [
            "eslint", "--no-config-lookup", "--config", str(ESLINT_CONFIG),
            "--format", "json",
        ]
        argv.extend(files)
        try:
            _rc, stdout, stderr = _run_process(argv, root, TIMEOUT_SECONDS)
        except subprocess.TimeoutExpired:
            return LinterResult((), False, f"eslint timed out after {TIMEOUT_SECONDS}s")
        except OSError as exc:
            return LinterResult((), False, f"eslint could not be started: {exc}")
        # Exit status ignored for the same reason the Python linter ignores it —
        # eslint also returns 1 whenever it reports an error. (Do not write the
        # other linter's name followed by a colon in a comment: it parses that as
        # an inline option directive and reports unrecognized-inline-option.)
        # Empty stdout means the tool never ran (e.g. the module is absent):
        # a real run always emits at least "[]". Coercing it to [] here would
        # report "ran fine, found nothing" and suppress the availability note,
        # which is the silent-degradation failure this whole seam exists to avoid.
        if not stdout.strip():
            return LinterResult(
                (), False, f"eslint produced no output: {_first_line(stderr)}"
            )
        try:
            raw = json.loads(stdout or "[]")
        except json.JSONDecodeError:
            return LinterResult(
                (), False, f"eslint output was not JSON: {_first_line(stderr, stdout)}"
            )
        return LinterResult(tuple(_eslint_findings(raw, root)), True)


def _relative_posix(file_path: str, root) -> str:
    """Repo-relative POSIX path — Finding.file is matched against git paths."""
    raw = str(file_path).replace(os.sep, "/")
    prefix = str(root).replace(os.sep, "/").rstrip("/") + "/"
    if raw.startswith(prefix):
        return raw[len(prefix):]
    return raw.lstrip("/")


def _eslint_findings(raw, root):
    for entry in raw:
        rel = _relative_posix(entry.get("filePath", ""), root)
        for msg in entry.get("messages", []):
            try:
                line = int(msg.get("line", 0) or 0)
                severity_code = int(msg.get("severity", 1))
            except (TypeError, ValueError):
                continue
            rule = msg.get("ruleId") or "eslint"
            yield Finding(
                file=rel,
                line=line,
                severity=Severity.HIGH if severity_code == 2 else Severity.LOW,
                category=_ESLINT_CATEGORY.get(rule, Category.CORRECTNESS),
                explanation=f"{msg.get('message', '')} ({rule})",
                source="eslint",
            )


def get_linters() -> tuple:
    return (PylintLinter(), EslintLinter())


def lint_files(files, root) -> tuple:
    """Run every applicable linter over `files`. Returns (findings, notes).

    Never raises. `notes` explains anything the caller must surface to a human —
    a missing tool or a truncated file list. Silence there would be the
    green-while-enforcing-nothing failure mode.
    """
    root_path = Path(root)
    findings: list = []
    notes: list = []
    for linter in get_linters():
        selected = sorted(f for f in files if linter.applies_to(f))
        if not selected:
            continue
        if len(selected) > MAX_FILES:
            notes.append(
                f"{linter.name}: only the first {MAX_FILES} of {len(selected)} files were linted"
            )
            selected = selected[:MAX_FILES]
        result = linter.run(selected, root_path)
        findings.extend(result.findings)
        if result.note:
            notes.append(result.note)
    return findings, notes


def refactor_opportunities(file: str, root, symbol=None) -> LinterResult:
    """Pylint's R (refactor) category only, for one file.

    `--disable=all --enable=R` is what makes this precise rather than a filter over
    everything: it asks pylint for exactly the category the tool is named for.
    """
    argv = [
        sys.executable, "-m", "pylint",
        "--output-format=json", "--score=n", "--persistent=no",
        "--disable=all", "--enable=R", file,
    ]
    try:
        _rc, stdout, stderr = _run_process(argv, root, TIMEOUT_SECONDS)
    except subprocess.TimeoutExpired:
        return LinterResult((), False, f"pylint timed out after {TIMEOUT_SECONDS}s")
    except OSError as exc:
        return LinterResult((), False, f"pylint could not be started: {exc}")
    try:
        raw = json.loads(stdout or "[]")
    except json.JSONDecodeError:
        return LinterResult(
            (), False, f"pylint output was not JSON: {_first_line(stderr, stdout)}"
        )
    if symbol:
        raw = [item for item in raw if str(item.get("obj", "")) == symbol]
    return LinterResult(tuple(_pylint_findings(raw)), True)
