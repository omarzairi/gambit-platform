from __future__ import annotations

from code_intel.analysis import (
    HeuristicAnalyzer,
    LLMAnalyzer,
    _parse_findings,
    analyze_diff,
    analyze_repo,
    get_analyzer,
)
from code_intel.models import Category, Chunk, Severity


def _chunk(code: str, start: int = 1) -> Chunk:
    return Chunk(path="x.py", symbol="s", start_line=start, end_line=start, code=code)


def test_heuristic_flags_eval_as_high_security():
    findings = HeuristicAnalyzer().analyze([_chunk("y = eval(user_input)", start=10)], "q")
    assert any(f.severity == Severity.HIGH and f.category == Category.SECURITY and f.line == 10
               for f in findings)


def test_heuristic_flags_bare_except_and_todo():
    findings = HeuristicAnalyzer().analyze([_chunk("except:\n    pass  # TODO fix", start=5)], "q")
    cats = {f.category for f in findings}
    assert Category.ERROR_HANDLING in cats
    assert Category.MAINTAINABILITY in cats


def test_heuristic_flags_hardcoded_secret():
    findings = HeuristicAnalyzer().analyze([_chunk('api_key = "sk-live-123"')], "q")
    assert any(f.category == Category.SECURITY for f in findings)


def test_heuristic_ignores_specific_except():
    findings = HeuristicAnalyzer().analyze([_chunk("except ValueError:")], "q")
    assert findings == []


def test_analyze_repo_end_to_end(tmp_path):
    (tmp_path / "bad.py").write_text("def run(x):\n    return eval(x)\n", encoding="utf-8")
    findings = analyze_repo(str(tmp_path), query="security", top_k=10)
    assert any(f.category == Category.SECURITY for f in findings)


def test_analyze_repo_empty(tmp_path):
    assert analyze_repo(str(tmp_path)) == []


def test_analyze_diff_parses_added_lines():
    diff = (
        "--- a/svc.py\n"
        "+++ b/svc.py\n"
        "@@ -1,2 +1,3 @@\n"
        " import os\n"
        "+result = eval(payload)\n"
        " done = True\n"
    )
    findings = analyze_diff(diff)
    assert len(findings) == 1
    assert findings[0].file == "svc.py"
    assert findings[0].line == 2
    assert findings[0].category == Category.SECURITY


def test_parse_findings_reads_json_array():
    text = 'noise [{"file":"a.py","line":3,"severity":"high","category":"security","explanation":"x"}] tail'
    findings = _parse_findings(text)
    assert len(findings) == 1
    assert findings[0].severity == Severity.HIGH


def test_parse_findings_returns_empty_on_garbage():
    assert _parse_findings("not json at all") == []


def test_get_analyzer_selects_by_env(monkeypatch):
    monkeypatch.setenv("CODE_INTEL_ANALYZER", "heuristic")
    assert isinstance(get_analyzer(), HeuristicAnalyzer)
    monkeypatch.setenv("CODE_INTEL_ANALYZER", "llm")
    assert isinstance(get_analyzer(), LLMAnalyzer)
    monkeypatch.setenv("CODE_INTEL_ANALYZER", "nope")
    try:
        get_analyzer()
        raise AssertionError("expected ValueError")
    except ValueError:
        pass
