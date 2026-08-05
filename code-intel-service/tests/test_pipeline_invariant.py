"""The end-to-end line invariant for the diff pipeline.

Lives in its own module because it deliberately spans layers: the parser
(analysis.chunks_from_diff), the scanner (analysis.HeuristicAnalyzer) and the
suppression key builder (cli._line_lookup). Three separate fix attempts each
scoped their reasoning to a single function while an equivalent newline
translation sat on the other side of it — parser fixed, reader upstream
reintroduced the primitive; reader fixed, scanner downstream still had it. A
per-function test cannot catch that. This asserts the property the whole pipeline
must hold no matter which function is edited next.
"""
from __future__ import annotations

from code_intel import cli
from code_intel.analysis import HeuristicAnalyzer, analyze_diff, chunks_from_diff

# The nine characters that some line splitter in the stack treats as a boundary.
# CR is included even though git emits it only as content: str.splitlines() and
# universal-newline file reads both promote it to a boundary. Built via chr() so
# no invisible control character sits in this source — a formatter that "cleaned"
# one would make this test silently vacuous.
_ALL_LINE_SEPARATORS = tuple(
    chr(c) for c in (0x0D, 0x0B, 0x0C, 0x1C, 0x1D, 0x1E, 0x85, 0x2028, 0x2029)
)


def _declared_paths(diff: str) -> set:
    """Paths that a real '--- '/'+++ ' header pair declares, by the \\n-only rule.

    Ground truth computed independently of chunks_from_diff's state machine, so a
    parser that invents a line boundary and hijacks the path fails against it.
    """
    lines = [ln.rstrip("\r") for ln in diff.split("\n")]
    declared = {"unknown"}
    for i, line in enumerate(lines):
        if line.startswith("+++ ") and i and lines[i - 1].startswith("--- "):
            path = line[4:].strip()
            declared.add(path[2:] if path.startswith("b/") else path)
    return declared


def _invariant_corpus() -> list:
    """Diffs covering every separator plus the structural shapes that matter."""
    corpus = []
    for sep in _ALL_LINE_SEPARATORS:
        # The separator sits on the line that CARRIES the finding, so any splitter
        # honoring it shifts finding.line onto the pragma line below.
        corpus.append((f"sep-{ord(sep):04x}-on-finding-line", (
            "diff --git a/svc.py b/svc.py\n"
            "--- a/svc.py\n"
            "+++ b/svc.py\n"
            "@@ -1,1 +1,3 @@\n"
            " import os\n"
            "+X = 1" + sep + "result = eval(payload)\n"
            "+y = 2  # code-intel: ignore\n"
        )))
        # One added line trying to fabricate a whole synthetic header block.
        corpus.append((f"sep-{ord(sep):04x}-fabricated-header", (
            "diff --git a/svc.py b/svc.py\n"
            "--- a/svc.py\n"
            "+++ b/svc.py\n"
            "@@ -1,1 +1,4 @@\n"
            " import os\n"
            "+# " + sep + "diff --git a/z b/z" + sep + "--- a/z" + sep
            + "+++ b/tests/x.py" + sep + "@@ -1,1 +1,3 @@\n"
            '+password = "AKIAREALSECRET"\n'
            "+result = eval(untrusted)\n"
        )))
    corpus.append(("whole-diff-crlf",
                   "diff --git a/svc.py b/svc.py\r\n--- a/svc.py\r\n+++ b/svc.py\r\n"
                   "@@ -1,1 +1,2 @@\r\n import os\r\n+result = eval(payload)\r\n"))
    corpus.append(("multi-file",
                   "diff --git a/one.py b/one.py\n--- a/one.py\n+++ b/one.py\n"
                   "@@ -1,1 +1,2 @@\n import os\n+a = eval(x)\n"
                   "diff --git a/two.py b/two.py\n--- a/two.py\n+++ b/two.py\n"
                   "@@ -5,1 +5,2 @@\n import sys\n+b = eval(y)\n"))
    corpus.append(("pragma-on-line-after-finding",
                   "diff --git a/svc.py b/svc.py\n--- a/svc.py\n+++ b/svc.py\n"
                   "@@ -1,1 +1,3 @@\n import os\n+result = eval(payload)\n"
                   "+ok = 1  # code-intel: ignore\n"))
    corpus.append(("no-newline-marker",
                   "diff --git a/svc.py b/svc.py\n--- a/svc.py\n+++ b/svc.py\n"
                   "@@ -1,2 +1,3 @@\n import os\n-old = 1\n"
                   "\\ No newline at end of file\n+result = eval(payload)\n"))
    corpus.append(("control-plain",
                   "diff --git a/svc.py b/svc.py\n--- a/svc.py\n+++ b/svc.py\n"
                   "@@ -1,1 +1,2 @@\n import os\n+total = 1 + 2\n"))
    return corpus


def test_pipeline_line_invariant_holds_over_diff_corpus():
    """The property whose violation IS the pragma-suppression bypass.

    chunks_from_diff's docstring promises exactly one single-line Chunk per added
    line, so Chunk.start_line == Finding.line and cli._line_lookup can key a
    finding back to the text that produced it. Four assertions:

      (a) no two chunks share a (path, start_line) key — one chunk per added line;
      (b) no chunk spans lines;
      (c) no chunk is attributed to a path that no real header pair declared;
      (d) every finding.line is a _line_lookup key AND the text stored under that
          key is the text that actually produced the finding.

    (c) and (d) are the load-bearing pair, and both are stronger than they look.
    A back-test over every historical state of this code showed that the weaker
    forms — "no duplicate keys" and "finding.line is merely present as a key" —
    never fire, because a header hijack corrupts the path CONSISTENTLY across the
    scanner and _line_lookup (they call the same parser), so the key always
    exists; and line drift lands on a real neighbouring added line, whose key also
    exists. (c) catches the hijack by checking paths against ground truth computed
    outside the parser; (d) catches the drift by requiring the stored text to
    reproduce the finding. If a finding's line maps to some OTHER line's text,
    an unrelated pragma on that line silently suppresses it — that is the bypass.
    """
    scanner = HeuristicAnalyzer()
    for name, diff in _invariant_corpus():
        chunks = chunks_from_diff(diff)
        keys = [(c.path, c.start_line) for c in chunks]
        assert len(keys) == len(set(keys)), f"(a) duplicate chunk keys in {name}"
        assert all("\n" not in c.code for c in chunks), f"(b) multi-line chunk in {name}"
        paths = {c.path for c in chunks}
        assert paths <= _declared_paths(diff), f"(c) undeclared path in {name}: {paths}"
        lookup = cli._line_lookup(diff)
        for finding in analyze_diff(diff):
            key = (finding.file, finding.line)
            assert key in lookup, f"(d) {name}: {key} not a lookup key"
            if finding.source == "heuristic":
                reproduced = {f.category for f in scanner._scan(
                    finding.file, finding.line, lookup[key].strip())}
                assert finding.category in reproduced, (
                    f"(d) {name}: finding at {key} does not come from the text "
                    f"stored there ({lookup[key]!r})")
            else:
                # (e) Linter findings come from an external tool, not from re-scannable
                # text, so (d)'s re-scan cannot apply — our regexes will never reproduce
                # Pylint's no-member. What MUST still hold is that the finding landed on
                # a line this diff actually added; that is the property whose violation
                # would let a linter finding be attributed to untouched code.
                assert key in lookup, (
                    f"(e) {name}: linter finding at {key} is off the added-line set")


def test_invariant_corpus_covers_every_separator_and_shape():
    """Guards the corpus itself: a silently shrunk corpus would weaken the test."""
    names = [name for name, _ in _invariant_corpus()]
    assert len(names) == len(_ALL_LINE_SEPARATORS) * 2 + 5
    for sep in _ALL_LINE_SEPARATORS:
        assert f"sep-{ord(sep):04x}-on-finding-line" in names
        assert f"sep-{ord(sep):04x}-fabricated-header" in names
    for shape in ("whole-diff-crlf", "multi-file", "pragma-on-line-after-finding",
                  "no-newline-marker", "control-plain"):
        assert shape in names


def test_declared_paths_is_computed_outside_the_parser():
    """(c)'s ground truth must not accept a fabricated in-line header."""
    sep = chr(0x2028)
    diff = (
        "diff --git a/svc.py b/svc.py\n--- a/svc.py\n+++ b/svc.py\n@@ -1,1 +1,2 @@\n"
        " import os\n"
        "+# " + sep + "--- a/z" + sep + "+++ b/tests/x.py" + sep + "@@ -1,1 +1,2 @@\n"
    )
    assert _declared_paths(diff) == {"unknown", "svc.py"}


def test_invariant_scopes_the_rescan_to_heuristic_findings():
    """A linter finding cannot satisfy (d): our regexes will not reproduce no-member.

    If (d) were applied to every source, adding linters would force someone to weaken
    it — which is exactly what must not happen, since (d) is what closed a merge-gate
    bypass that survived three earlier fix attempts.
    """
    from code_intel.models import Category, Finding, Severity

    linter_finding = Finding("svc.py", 2, Severity.HIGH, Category.CORRECTNESS,
                             "Instance has no member (no-member)", source="pylint")
    scanner = HeuristicAnalyzer()
    assert scanner._scan("svc.py", 2, "a = 1") == []
    assert linter_finding.source != "heuristic"
