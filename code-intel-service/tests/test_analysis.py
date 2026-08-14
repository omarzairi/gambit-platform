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


# Separators str.splitlines() treats as line boundaries but git never emits as
# one. Built from explicit codepoints via chr() rather than written inline: a raw
# control character in source is invisible, and an editor or formatter that
# "cleaned" it would make these regression tests silently vacuous. FORM FEED is
# the non-adversarial member — form feeds appear in real source as page breaks.
_VT = chr(0x0B)          # LINE TABULATION
_FF = chr(0x0C)          # FORM FEED
_FS = chr(0x1C)          # FILE SEPARATOR
_GS = chr(0x1D)          # GROUP SEPARATOR
_RS = chr(0x1E)          # RECORD SEPARATOR
_NEL = chr(0x85)         # NEXT LINE
_LS = chr(0x2028)        # LINE SEPARATOR
_PS = chr(0x2029)        # PARAGRAPH SEPARATOR
_CR = chr(0x0D)          # CARRIAGE RETURN

_SPLITLINES_ONLY_SEPARATORS = (_VT, _FF, _FS, _GS, _RS, _NEL, _LS, _PS)

# CR belongs in the matrix even though git DOES emit it (as content, inside a
# line, never as a terminator). splitlines() and universal-newline file reads
# both promote it to a boundary, so it is the ninth member of the same class and
# was missing from every earlier separator matrix.
_ALL_LINE_SEPARATORS = _SPLITLINES_ONLY_SEPARATORS + (_CR,)


def _fabricated_header_diff(sep: str, hijack_to: str = "tests/x.py") -> str:
    """A diff whose SINGLE added line tries to fabricate a synthetic header block.

    If the parser split on `sep`, this one line would be torn into pseudo-lines:
    a fake 'diff --git' clears hunk state, a fake '--- a/z' supplies the paired
    header, and '+++ b/<ignored path>' then hijacks current_file onto a path the
    ignore globs suppress — satisfying both halves of the header guard at once.
    """
    inner = (
        "# " + sep
        + "diff --git a/z b/z" + sep
        + "--- a/z" + sep
        + "+++ b/" + hijack_to + sep
        + "@@ -1,1 +1,3 @@"
    )
    return (
        "diff --git a/svc.py b/svc.py\n"
        "--- a/svc.py\n"
        "+++ b/svc.py\n"
        "@@ -1,1 +1,4 @@\n"
        " import os\n"
        "+" + inner + "\n"
        '+password = "AKIAREALSECRET"\n'
        "+result = eval(untrusted)\n"
    )


def test_line_separator_cannot_fabricate_a_file_header():
    """U+2028 LINE SEPARATOR must not be treated as a diff line boundary."""
    diff = _fabricated_header_diff(_LS)
    chunks = chunks_from_diff(diff)
    assert [c.path for c in chunks] == ["svc.py", "svc.py", "svc.py"]
    assert [c.start_line for c in chunks] == [2, 3, 4]
    findings = analyze_diff(diff)
    assert len(findings) == 2
    assert {f.file for f in findings} == {"svc.py"}
    assert all(f.severity == Severity.HIGH for f in findings)


def test_form_feed_cannot_fabricate_a_file_header():
    """A form feed is the case that shows up in real source, not just in attacks."""
    diff = _fabricated_header_diff(_FF)
    chunks = chunks_from_diff(diff)
    assert [c.path for c in chunks] == ["svc.py", "svc.py", "svc.py"]
    assert [c.start_line for c in chunks] == [2, 3, 4]
    findings = analyze_diff(diff)
    assert len(findings) == 2
    assert {f.file for f in findings} == {"svc.py"}
    assert all(f.severity == Severity.HIGH for f in findings)


def test_no_splitlines_separator_is_a_diff_line_boundary():
    """Every separator in the class, against both suppression globs."""
    for sep in _ALL_LINE_SEPARATORS:
        for hijack_to in ("tests/x.py", "test_evil.py"):
            findings = analyze_diff(_fabricated_header_diff(sep, hijack_to))
            assert len(findings) == 2, (hex(ord(sep)), hijack_to)
            assert {f.file for f in findings} == {"svc.py"}, (hex(ord(sep)), hijack_to)
            assert sorted(f.line for f in findings) == [3, 4], (hex(ord(sep)), hijack_to)


def _finding_bearing_diff(sep: str) -> str:
    """Put the separator ON the line that carries the finding.

    Earlier separator tests all placed it on a comment line that yields no
    finding, so the findings came from following clean lines and nothing drifted
    — which is why the suite stayed green through two live bypasses. Here the
    eval() sits AFTER the separator on the same added line, so any splitter that
    honors `sep` reports the finding at line 3 instead of line 2.
    """
    return (
        "diff --git a/svc.py b/svc.py\n"
        "--- a/svc.py\n"
        "+++ b/svc.py\n"
        "@@ -1,1 +1,3 @@\n"
        " import os\n"
        "+X = 1" + sep + "result = eval(payload)\n"
        "+y = 2  # code-intel: ignore\n"
    )


def test_separator_on_the_finding_line_does_not_shift_the_line_number():
    """The value that actually drifts is finding.line — assert it directly."""
    for sep in _ALL_LINE_SEPARATORS:
        findings = analyze_diff(_finding_bearing_diff(sep))
        assert len(findings) == 1, hex(ord(sep))
        assert findings[0].category == Category.SECURITY, hex(ord(sep))
        assert findings[0].file == "svc.py", hex(ord(sep))
        # 2 is the added line that carries the eval; 3 is the pragma line that
        # would silently suppress it if the line number drifted.
        assert findings[0].line == 2, (hex(ord(sep)), findings[0].line)


def test_separator_cannot_push_a_finding_past_end_of_hunk():
    """Drift past EOF yields an invalid line, and GitHub 422s the whole batch."""
    crafted = (_FF.join(["a = 1"] * 7)) + _FF + "result = eval(payload)"
    diff = (
        "diff --git a/svc.py b/svc.py\n"
        "--- a/svc.py\n"
        "+++ b/svc.py\n"
        "@@ -1,1 +1,2 @@\n"
        " import os\n"
        "+" + crafted + "\n"
    )
    findings = analyze_diff(diff)
    assert len(findings) == 1
    assert findings[0].line == 2   # not 9


def test_analyzer_reports_multi_line_chunks_at_real_offsets():
    """A genuine multi-line chunk (the ingestion shape) still offsets by \\n."""
    chunk = Chunk(path="m.py", symbol="f", start_line=10, end_line=12,
                  code="a = 1\nb = eval(x)\nc = 3")
    findings = HeuristicAnalyzer().analyze([chunk], "q")
    assert [f.line for f in findings] == [11]


def test_fabricated_hunk_header_cannot_invent_a_line_number():
    """A crafted '@@ -900' would comment past EOF and 422 the whole batch."""
    diff = (
        "diff --git a/svc.py b/svc.py\n"
        "--- a/svc.py\n"
        "+++ b/svc.py\n"
        "@@ -1,1 +1,3 @@\n"
        " import os\n"
        "+# " + _LS + "@@ -900,1 +900,1 @@\n"
        "+result = eval(untrusted)\n"
    )
    findings = analyze_diff(diff)
    assert len(findings) == 1
    assert findings[0].file == "svc.py"
    assert findings[0].line == 3


def test_crlf_diff_parses_headers_and_content():
    """A trailing '\\r' is stripped, or neither the header nor prefix checks match."""
    diff = (
        "diff --git a/svc.py b/svc.py\r\n"
        "--- a/svc.py\r\n"
        "+++ b/svc.py\r\n"
        "@@ -1,1 +1,2 @@\r\n"
        " import os\r\n"
        "+result = eval(payload)\r\n"
    )
    findings = analyze_diff(diff)
    assert len(findings) == 1
    assert findings[0].file == "svc.py"
    assert findings[0].line == 2


def test_file_legitimately_named_plus_plus_is_attributed_correctly():
    """'++weird.py' is a valid filename; its real header must still parse."""
    diff = (
        "diff --git a/++weird.py b/++weird.py\n"
        "--- a/++weird.py\n"
        "+++ b/++weird.py\n"
        "@@ -1,1 +1,2 @@\n"
        " import os\n"
        "+result = eval(payload)\n"
    )
    findings = analyze_diff(diff)
    assert len(findings) == 1
    assert findings[0].file == "++weird.py"
    assert findings[0].line == 2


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


def test_parse_findings_reads_patch_and_tags_source_llm():
    text = ('[{"file":"a.py","line":1,"severity":"high","category":"security",'
            '"explanation":"x","suggested_patch":"--- a\\n+++ b\\n"}]')
    finding = _parse_findings(text)[0]
    assert finding.suggested_patch == "--- a\n+++ b\n"
    assert finding.source == "llm"


# --- Task 4: linter composition -------------------------------------------------

import code_intel.analysis as _analysis  # noqa: E402
from code_intel.models import Finding as _Finding  # noqa: E402

DIFF_TWO_ADDED = (
    "diff --git a/svc.py b/svc.py\n--- a/svc.py\n+++ b/svc.py\n"
    "@@ -1,1 +1,3 @@\n import os\n+a = 1\n+b = 2\n"
)


def _lint_stub(monkeypatch, findings, notes=()):
    monkeypatch.setattr(
        _analysis, "lint_files", lambda files, root: (list(findings), list(notes))
    )


def test_analyze_diff_without_repo_root_never_lints(monkeypatch):
    """Backward compatibility: the no-root path must not touch the filesystem."""

    def boom(files, root):
        raise AssertionError("lint_files must not be called without repo_root")

    monkeypatch.setattr(_analysis, "lint_files", boom)
    assert analyze_diff(DIFF_TWO_ADDED) == []


def test_analyze_diff_includes_linter_findings_on_added_lines(monkeypatch):
    hit = _Finding("svc.py", 2, Severity.HIGH, Category.CORRECTNESS, "no-member", source="pylint")
    _lint_stub(monkeypatch, [hit])
    findings = analyze_diff(DIFF_TWO_ADDED, repo_root=".")
    assert [(f.file, f.line, f.source) for f in findings] == [("svc.py", 2, "pylint")]


def test_analyze_diff_drops_linter_findings_on_untouched_lines(monkeypatch):
    """A pre-existing problem on a line the author never touched must not fail their PR."""
    stale = _Finding("svc.py", 99, Severity.HIGH, Category.CORRECTNESS, "old", source="pylint")
    _lint_stub(monkeypatch, [stale])
    assert analyze_diff(DIFF_TWO_ADDED, repo_root=".") == []


def test_analyze_diff_detailed_returns_linter_notes(monkeypatch):
    _lint_stub(monkeypatch, [], ["pylint is not installed"])
    findings, notes = _analysis.analyze_diff_detailed(DIFF_TWO_ADDED, repo_root=".")
    assert findings == []
    assert notes == ["pylint is not installed"]


def test_analyze_diff_detailed_without_root_reports_no_notes():
    findings, notes = _analysis.analyze_diff_detailed(DIFF_TWO_ADDED)
    assert notes == []


def test_build_prompt_includes_static_analysis_when_supplied():
    prompt = _build_prompt("security", "# x.py:1 (s)\ny = 1", "x.py:1 no-member (pylint)")
    assert "STATIC ANALYSIS" in prompt
    assert "no-member" in prompt


def test_build_prompt_omits_static_analysis_section_when_empty():
    assert "STATIC ANALYSIS" not in _build_prompt("security", "code")


# --- Task 5: get_refactor_suggestion --------------------------------------------

import json as _json  # noqa: E402

import code_intel.linters as _linters  # noqa: E402

REFACTOR_JSON = _json.dumps([
    {"type": "refactor", "message-id": "R0914", "path": "svc.py", "line": 10,
     "symbol": "too-many-locals", "message": "Too many local variables", "obj": "run"},
    {"type": "refactor", "message-id": "R0912", "path": "svc.py", "line": 40,
     "symbol": "too-many-branches", "message": "Too many branches", "obj": "other"},
])


def _pylint_stub(monkeypatch, payload=REFACTOR_JSON, record=None):
    def fake(argv, cwd, timeout):
        if record is not None:
            record.append(argv)
        return 4, payload, ""

    monkeypatch.setattr(_linters, "_run_process", fake)


def test_get_refactor_suggestion_returns_pylint_refactor_items(monkeypatch, tmp_path):
    target = tmp_path / "svc.py"
    target.write_text("x = 1\n", encoding="utf-8")
    _pylint_stub(monkeypatch)
    findings = _analysis.get_refactor_suggestion(str(target))
    assert [f.line for f in findings] == [10, 40]
    assert {f.source for f in findings} == {"pylint"}


def test_get_refactor_suggestion_filters_by_symbol(monkeypatch, tmp_path):
    target = tmp_path / "svc.py"
    target.write_text("x = 1\n", encoding="utf-8")
    _pylint_stub(monkeypatch)
    assert [f.line for f in _analysis.get_refactor_suggestion(str(target), symbol="run")] == [10]


def test_get_refactor_suggestion_enables_only_the_refactor_category(monkeypatch, tmp_path):
    target = tmp_path / "svc.py"
    target.write_text("x = 1\n", encoding="utf-8")
    record = []
    _pylint_stub(monkeypatch, payload="[]", record=record)
    _analysis.get_refactor_suggestion(str(target))
    assert "--disable=all" in record[0]
    assert "--enable=R" in record[0]


def test_get_refactor_suggestion_missing_file_returns_empty():
    assert _analysis.get_refactor_suggestion("no/such/file.py") == []


def test_get_refactor_suggestion_is_exported():
    from code_intel import get_refactor_suggestion as exported

    assert callable(exported)
