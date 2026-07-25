from __future__ import annotations

from code_intel import suppress
from code_intel.models import Category, Finding, Severity


def _finding(path="a.py", line=1, severity=Severity.HIGH):
    return Finding(path, line, severity, Category.SECURITY, "eval used")


def test_load_missing_file_yields_empty():
    assert suppress.load("does/not/exist.ignore").patterns == ()


def test_load_none_yields_empty():
    assert suppress.load(None).patterns == ()


def test_load_skips_comments_and_blanks(tmp_path):
    f = tmp_path / ".code-intelignore"
    f.write_text("# a comment\n\n**/tests/**\n   \nconftest.py\n", encoding="utf-8")
    assert suppress.load(f).patterns == ("**/tests/**", "conftest.py")


def test_load_non_utf8_file_yields_empty(tmp_path):
    """A stray non-UTF-8 byte must not crash the gate — UnicodeDecodeError is a
    ValueError, so `except OSError` alone would let it escape."""
    bad = tmp_path / ".code-intelignore"
    bad.write_bytes(b"\xff\xfe**/tests/**\n")
    assert suppress.load(bad).patterns == ()


def test_is_excluded_matches_nested_and_top_level():
    sup = suppress.Suppressions(("**/tests/**",))
    assert suppress.is_excluded("pkg/tests/test_x.py", sup)
    assert suppress.is_excluded("tests/test_x.py", sup)  # '**/'-stripped retry
    assert not suppress.is_excluded("src/main.py", sup)


def test_is_excluded_is_case_sensitive_on_every_platform():
    """fnmatch.fnmatch would fold case on Windows; fnmatchcase must not."""
    sup = suppress.Suppressions(("**/Tests/**",))
    assert not suppress.is_excluded("tests/x.py", sup)


def test_is_excluded_empty_suppressions_matches_nothing():
    assert not suppress.is_excluded("anything.py", suppress.Suppressions())


def test_is_excluded_bare_pattern_matches_only_at_top_level():
    """Deliberately NOT gitignore semantics: an unanchored pattern with no
    wildcard cannot cross '/'. Write '**/conftest.py' to match at any depth."""
    sup = suppress.Suppressions(("conftest.py",))
    assert suppress.is_excluded("conftest.py", sup)
    assert not suppress.is_excluded("pkg/conftest.py", sup)
    assert suppress.is_excluded("pkg/conftest.py", suppress.Suppressions(("**/conftest.py",)))


def test_apply_drops_excluded_paths():
    sup = suppress.Suppressions(("**/tests/**",))
    kept, dropped = suppress.apply([_finding("tests/t.py"), _finding("src/m.py")], sup, {})
    assert [f.file for f in kept] == ["src/m.py"]
    assert [f.file for f in dropped] == ["tests/t.py"]


def test_apply_drops_pragma_lines_regardless_of_comment_syntax():
    findings = [_finding("a.py", 1), _finding("b.ts", 2), _finding("c.py", 3)]
    lookup = {
        ("a.py", 1): "x = eval(y)  # code-intel: ignore",
        ("b.ts", 2): "const z = eval(q); // code-intel: ignore",
        ("c.py", 3): "w = eval(v)",
    }
    kept, dropped = suppress.apply(findings, suppress.Suppressions(), lookup)
    assert [f.file for f in kept] == ["c.py"]
    assert len(dropped) == 2


def test_apply_keeps_findings_with_no_matching_source_line():
    kept, dropped = suppress.apply([_finding()], suppress.Suppressions(), {})
    assert len(kept) == 1
    assert dropped == []


def test_blocking_filters_by_severity():
    findings = [_finding(severity=Severity.HIGH), _finding(severity=Severity.LOW)]
    out = suppress.blocking(findings, {Severity.HIGH, Severity.CRITICAL})
    assert [f.severity for f in out] == [Severity.HIGH]


def test_blocking_empty_threshold_blocks_nothing():
    assert suppress.blocking([_finding()], set()) == []
