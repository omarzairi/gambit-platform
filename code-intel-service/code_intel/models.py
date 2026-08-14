from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class Severity(str, Enum):  # noqa: UP042 — StrEnum needs py3.11; local dev is py3.9, CI is py3.12
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class Category(str, Enum):  # noqa: UP042 — StrEnum needs py3.11; local dev is py3.9, CI is py3.12
    SECURITY = "security"
    ERROR_HANDLING = "error-handling"
    MAINTAINABILITY = "maintainability"
    PERFORMANCE = "performance"
    CORRECTNESS = "correctness"


@dataclass(frozen=True)
class Chunk:
    path: str
    symbol: str
    start_line: int
    end_line: int
    code: str


@dataclass(frozen=True)
class Finding:
    file: str
    line: int
    severity: Severity
    category: Category
    explanation: str
    suggested_fix: str | None = None
    # A unified diff, when the producing source can emit one. Kept separate from
    # suggested_fix (prose) because the heuristics produce useful sentences and no
    # patch, while a linter may produce a patch and a terse message — one field
    # cannot carry both without losing information.
    suggested_patch: str | None = None
    # Which producer emitted this: "heuristic" | "pylint" | "eslint" | "llm".
    # tests/test_pipeline_invariant.py branches on this: its re-scan assertion is
    # only valid for heuristic findings, since re-scanning a line with our regexes
    # cannot reproduce Pylint's no-member.
    source: str = "heuristic"

    def to_dict(self) -> dict:
        return {
            "file": self.file,
            "line": self.line,
            "severity": self.severity.value,
            "category": self.category.value,
            "explanation": self.explanation,
            "suggested_fix": self.suggested_fix,
            "suggested_patch": self.suggested_patch,
            "source": self.source,
        }
