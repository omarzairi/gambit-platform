"""Suppression rules for code-intel findings.

Two mechanisms: path globs from a `.code-intelignore` file (for systemic cases
like test fixtures that legitimately contain `eval`), and an inline pragma (for
one-offs in production code). Kept free of I/O beyond reading the ignore file so
the matching logic stays unit-testable.
"""
from __future__ import annotations

import fnmatch
import os
from dataclasses import dataclass
from pathlib import Path

from .models import Finding, Severity

PRAGMA = "code-intel: ignore"
DEFAULT_IGNORE_FILE = "cicd/security/.code-intelignore"


@dataclass(frozen=True)
class Suppressions:
    """Exclude globs loaded from a `.code-intelignore` file."""

    patterns: tuple[str, ...] = ()


def load(path) -> Suppressions:
    """Parse an ignore file: one glob per line, '#' comments, blank lines skipped.

    A missing or unreadable file yields empty Suppressions — suppression is a
    convenience, never a hard dependency, so it must not break analysis.
    """
    if path is None:
        return Suppressions()
    try:
        text = Path(path).read_text(encoding="utf-8")
    except (UnicodeDecodeError, OSError):
        return Suppressions()
    patterns = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        patterns.append(line)
    return Suppressions(tuple(patterns))


def is_excluded(path: str, sup: Suppressions) -> bool:
    """True if `path` matches any glob.

    Uses `fnmatchcase` (not `fnmatch`) so behavior is identical on Windows and
    Linux — `fnmatch` folds case via os.path.normcase on Windows only.

    Because fnmatch's `*` crosses `/`, a leading `**/` would otherwise demand at
    least one parent segment. Exact rule, per pattern:
      1. fnmatchcase(path, pattern)
      2. if pattern starts with '**/': fnmatchcase(path, pattern[3:])
    So '**/tests/**' matches 'a/tests/x.py' (1) and 'tests/x.py' (2).
    These are NOT gitignore semantics.
    """
    candidate = path.replace(os.sep, "/")
    for pattern in sup.patterns:
        if fnmatch.fnmatchcase(candidate, pattern):
            return True
        if pattern.startswith("**/") and fnmatch.fnmatchcase(candidate, pattern[3:]):
            return True
    return False


def apply(findings: list[Finding], sup: Suppressions, line_lookup: dict) -> tuple[list[Finding], list[Finding]]:
    """Split findings into (kept, dropped).

    `line_lookup` maps (file, line) -> source text of that line, used for the
    inline pragma check. A finding with no entry is kept.
    """
    kept: list[Finding] = []
    dropped: list[Finding] = []
    for finding in findings:
        if is_excluded(finding.file, sup):
            dropped.append(finding)
            continue
        if PRAGMA in line_lookup.get((finding.file, finding.line), ""):
            dropped.append(finding)
            continue
        kept.append(finding)
    return kept, dropped


def blocking(findings: list[Finding], block_on: set[Severity]) -> list[Finding]:
    """Findings whose severity is in `block_on` — these fail the CI gate."""
    return [f for f in findings if f.severity in block_on]
