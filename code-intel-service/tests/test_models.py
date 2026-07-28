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
        "suggested_patch": None,
        "source": "heuristic",
    }


def test_finding_suggested_fix_defaults_to_none():
    f = Finding("a.py", 1, Severity.LOW, Category.MAINTAINABILITY, "todo")
    assert f.to_dict()["suggested_fix"] is None


def test_finding_defaults_patch_to_none_and_source_to_heuristic():
    """source drives the pipeline invariant's (d)/(e) split — it is not decoration."""
    f = Finding("a.py", 1, Severity.LOW, Category.MAINTAINABILITY, "todo")
    assert f.to_dict()["suggested_patch"] is None
    assert f.to_dict()["source"] == "heuristic"


def test_finding_carries_a_patch_and_a_source():
    patch = "--- a/a.py\n+++ b/a.py\n@@ -1 +1 @@\n-x = eval(y)\n+x = int(y)\n"
    f = Finding("a.py", 1, Severity.HIGH, Category.SECURITY, "eval used",
                "parse instead", patch, "eslint")
    assert f.to_dict()["suggested_patch"] == patch
    assert f.to_dict()["source"] == "eslint"
