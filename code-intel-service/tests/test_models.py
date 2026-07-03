from __future__ import annotations

from code_intel.models import Category, Finding, Severity


def test_finding_to_dict_serializes_enums_to_values():
    f = Finding("a.py", 3, Severity.HIGH, Category.SECURITY, "eval used", "use ast.literal_eval")
    assert f.to_dict() == {
        "file": "a.py",
        "line": 3,
        "severity": "high",
        "category": "security",
        "explanation": "eval used",
        "suggested_fix": "use ast.literal_eval",
    }


def test_finding_suggested_fix_defaults_to_none():
    f = Finding("a.py", 1, Severity.LOW, Category.MAINTAINABILITY, "todo")
    assert f.to_dict()["suggested_fix"] is None
