from __future__ import annotations

import sys
import types

from code_intel.analysis import (
    HeuristicAnalyzer,
    LLMAnalyzer,
    _build_prompt,
    _parse_findings,
    analyze_diff,
    analyze_repo,
    chunks_from_diff,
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


def _install_fake_langchain(monkeypatch, response):
    """Inject a stub `langchain.chat_models` so the LLM path is testable offline."""
    captured = {}

    class FakeLLM:
        def invoke(self, prompt):
            captured["prompt"] = prompt
            return response

    def init_chat_model(model, model_provider=None):
        captured["model"] = model
        captured["provider"] = model_provider
        return FakeLLM()

    fake = types.ModuleType("langchain.chat_models")
    fake.init_chat_model = init_chat_model
    monkeypatch.setitem(sys.modules, "langchain", types.ModuleType("langchain"))
    monkeypatch.setitem(sys.modules, "langchain.chat_models", fake)
    return captured


def test_build_prompt_states_focus_and_json_contract():
    prompt = _build_prompt("security", "# x.py:1 (s)\ny = 1")
    assert "Focus: security" in prompt
    assert "JSON array" in prompt
    assert "# x.py:1 (s)" in prompt


def test_llm_analyzer_wires_model_context_and_parses_findings(monkeypatch):
    class Resp:
        content = '[{"file":"x.py","line":7,"severity":"high","category":"security","explanation":"eval"}]'

    captured = _install_fake_langchain(monkeypatch, Resp())
    findings = LLMAnalyzer("anthropic", "claude-x").analyze([_chunk("y = eval(z)", start=7)], "security")
    assert captured["model"] == "claude-x"
    assert captured["provider"] == "anthropic"
    assert "x.py:7 (s)" in captured["prompt"]
    assert len(findings) == 1
    assert findings[0].severity == Severity.HIGH


def test_llm_analyzer_handles_non_string_content(monkeypatch):
    """Anthropic-style block lists must be stringified, not crash."""

    class Resp:
        content = [{"type": "text", "text": "no findings"}]

    _install_fake_langchain(monkeypatch, Resp())
    assert LLMAnalyzer("anthropic", "claude-x").analyze([_chunk("x = 1")], "q") == []


def test_llm_analyzer_handles_response_without_content_attr(monkeypatch):
    _install_fake_langchain(monkeypatch, "plain string response, no .content")
    assert LLMAnalyzer("anthropic", "claude-x").analyze([_chunk("x = 1")], "q") == []


def test_added_line_starting_with_plus_plus_is_content_not_a_header():
    """An added line whose content is '++ x' renders as '+++ x' in a diff.

    Misreading it as a file header hijacks the current file for the rest of the
    hunk; if the hijacked path matches an ignore glob, every later finding gets
    silently reclassified as suppressed and the gate is disarmed.
    """
    diff = (
        "diff --git a/svc.py b/svc.py\n"
        "--- a/svc.py\n"
        "+++ b/svc.py\n"
        "@@ -1,1 +1,3 @@\n"
        " import os\n"
        "+++ tests/x\n"
        "+result = eval(payload)\n"
    )
    chunks = chunks_from_diff(diff)
    assert [c.path for c in chunks] == ["svc.py", "svc.py"]
    assert [c.code for c in chunks] == ["++ tests/x", "result = eval(payload)"]
    assert [c.start_line for c in chunks] == [2, 3]


def test_malicious_plus_plus_diff_still_yields_findings():
    """Regression for the gate-disarming payload: 2 findings, not 0."""
    diff = ' ctx\n+++ tests/x\n+password = "AKIAREALSECRET"\n+result = eval(untrusted)\n'
    findings = analyze_diff(diff)
    assert len(findings) == 2
    assert all(f.severity == Severity.HIGH for f in findings)
    assert all(f.file != "tests/x" for f in findings)


def test_multi_file_diff_parses_every_real_header():
    diff = (
        "diff --git a/one.py b/one.py\n"
        "--- a/one.py\n"
        "+++ b/one.py\n"
        "@@ -1,1 +1,2 @@\n"
        " import os\n"
        "+a = eval(x)\n"
        "diff --git a/two.py b/two.py\n"
        "--- a/two.py\n"
        "+++ b/two.py\n"
        "@@ -5,1 +5,2 @@\n"
        " import sys\n"
        "+b = eval(y)\n"
    )
    chunks = chunks_from_diff(diff)
    assert [(c.path, c.start_line) for c in chunks] == [("one.py", 2), ("two.py", 6)]


def test_no_newline_marker_does_not_shift_later_line_numbers():
    """'\\ No newline at end of file' is a marker, not a line of content.

    Counting it reports later added lines one line too high, and one wrong line
    makes GitHub reject the whole inline review batch with a 422.
    """
    diff = (
        "diff --git a/svc.py b/svc.py\n"
        "--- a/svc.py\n"
        "+++ b/svc.py\n"
        "@@ -1,2 +1,3 @@\n"
        " import os\n"
        "-old = 1\n"
        "\\ No newline at end of file\n"
        "+result = eval(payload)\n"
    )
    findings = analyze_diff(diff)
    assert len(findings) == 1
    assert findings[0].line == 2


def test_analyze_diff_with_no_added_lines_returns_empty():
    diff = "--- a/svc.py\n+++ b/svc.py\n@@ -1,2 +1,1 @@\n import os\n-removed = 1\n"
    assert analyze_diff(diff) == []


def test_analyze_diff_empty_input_returns_empty():
    assert analyze_diff("") == []


def test_parse_findings_reads_json_array():
    text = 'noise [{"file":"a.py","line":3,"severity":"high","category":"security","explanation":"x"}] tail'
    findings = _parse_findings(text)
    assert len(findings) == 1
    assert findings[0].severity == Severity.HIGH


def test_parse_findings_returns_empty_on_garbage():
    assert _parse_findings("not json at all") == []


def test_parse_findings_returns_empty_on_malformed_json_array():
    """Both brackets present but the contents are not valid JSON."""
    assert _parse_findings('here you go [{"file": "a.py" oops no comma}] done') == []


def test_parse_findings_skips_items_missing_required_keys():
    text = '[{"line": 1, "severity": "high"}, {"file":"b.py","line":2,"explanation":"ok"}]'
    findings = _parse_findings(text)
    assert [f.file for f in findings] == ["b.py"]


def test_parse_findings_coerces_unknown_severity_and_category():
    """Unknown enum values from an LLM must degrade, not raise."""
    text = '[{"file":"a.py","line":1,"severity":"catastrophic","category":"vibes","explanation":"x"}]'
    findings = _parse_findings(text)
    assert findings[0].severity == Severity.LOW
    assert findings[0].category == Category.CORRECTNESS


def test_parse_findings_normalizes_underscore_category():
    text = '[{"file":"a.py","line":1,"severity":"medium","category":"error_handling","explanation":"x"}]'
    assert _parse_findings(text)[0].category == Category.ERROR_HANDLING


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
