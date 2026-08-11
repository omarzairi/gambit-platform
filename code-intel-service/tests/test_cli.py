from __future__ import annotations

import io
import json

from code_intel import cli

DIFF_WITH_EVAL = (
    "--- a/svc.py\n"
    "+++ b/svc.py\n"
    "@@ -1,1 +1,2 @@\n"
    " import os\n"
    "+result = eval(payload)\n"
)

CLEAN_DIFF = (
    "--- a/svc.py\n"
    "+++ b/svc.py\n"
    "@@ -1,1 +1,2 @@\n"
    " import os\n"
    "+total = 1 + 2\n"
)


def _write(tmp_path, text, name="pr.patch"):
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return str(path)


def _run(tmp_path, diff, *extra):
    return cli.main(["review", "--diff-file", _write(tmp_path, diff),
                     "--ignore-file", "no-such-ignore-file", *extra])


def test_exit_zero_on_clean_diff(tmp_path):
    assert _run(tmp_path, CLEAN_DIFF) == 0


def test_exit_one_on_surviving_high(tmp_path, capsys):
    assert _run(tmp_path, DIFF_WITH_EVAL) == 1
    assert "eval" in capsys.readouterr().out


def test_glob_suppression_makes_it_pass(tmp_path):
    ignore = tmp_path / ".code-intelignore"
    ignore.write_text("svc.py\n", encoding="utf-8")
    rc = cli.main(["review", "--diff-file", _write(tmp_path, DIFF_WITH_EVAL),
                   "--ignore-file", str(ignore)])
    assert rc == 0


def test_pragma_suppression_makes_it_pass(tmp_path):
    diff = (
        "--- a/svc.py\n+++ b/svc.py\n@@ -1,1 +1,2 @@\n import os\n"
        "+result = eval(payload)  # code-intel: ignore\n"
    )
    assert _run(tmp_path, diff) == 0


def test_github_review_payload_shape(tmp_path, capsys):
    rc = _run(tmp_path, DIFF_WITH_EVAL, "--format", "github-review")
    payload = json.loads(capsys.readouterr().out)
    assert rc == 1
    assert payload["blocking_count"] == 1
    assert payload["summary"].startswith(cli.MARKER)
    assert payload["review"]["event"] == "COMMENT"
    comment = payload["review"]["comments"][0]
    assert comment["path"] == "svc.py"
    assert comment["line"] == 2
    assert comment["side"] == "RIGHT"
    assert "security" in comment["body"]


def test_github_review_has_no_comments_when_clean(tmp_path, capsys):
    _run(tmp_path, CLEAN_DIFF, "--format", "github-review")
    payload = json.loads(capsys.readouterr().out)
    assert payload["review"]["comments"] == []
    assert payload["blocking_count"] == 0


def test_json_format_reports_counts(tmp_path, capsys):
    _run(tmp_path, DIFF_WITH_EVAL, "--format", "json")
    payload = json.loads(capsys.readouterr().out)
    assert payload["summary"] == {"total": 1, "blocking": 1, "suppressed": 0}
    assert payload["findings"][0]["file"] == "svc.py"


def test_suppressed_findings_are_counted_in_json(tmp_path, capsys):
    ignore = tmp_path / ".code-intelignore"
    ignore.write_text("svc.py\n", encoding="utf-8")
    cli.main(["review", "--diff-file", _write(tmp_path, DIFF_WITH_EVAL),
              "--ignore-file", str(ignore), "--format", "json"])
    payload = json.loads(capsys.readouterr().out)
    assert payload["summary"] == {"total": 0, "blocking": 0, "suppressed": 1}


def test_stdin_diff(tmp_path, monkeypatch):
    monkeypatch.setattr("sys.stdin", io.StringIO(DIFF_WITH_EVAL))
    assert cli.main(["review", "--diff-file", "-",
                     "--ignore-file", "no-such-ignore-file"]) == 1


def test_empty_diff_is_clean(tmp_path, capsys):
    assert _run(tmp_path, "") == 0
    assert "No findings" in capsys.readouterr().out


def test_block_on_medium_catches_lower_severity(tmp_path):
    """A bare except is MEDIUM — invisible to the default high,critical gate."""
    diff = "--- a/s.py\n+++ b/s.py\n@@ -1,0 +1,1 @@\n+except:\n"
    assert _run(tmp_path, diff) == 0
    assert _run(tmp_path, diff, "--block-on", "medium,high,critical") == 1


def test_unknown_block_on_severity_raises(tmp_path):
    """A typo must not silently disable the gate."""
    try:
        _run(tmp_path, CLEAN_DIFF, "--block-on", "hgih")
        raise AssertionError("expected ValueError")
    except ValueError as exc:
        assert "hgih" in str(exc)


def _fabricated_header_diff(sep: str, hijack_to: str = "tests/x.py") -> str:
    """One added line that would fabricate a header block if the parser split on `sep`."""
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


def test_fabricated_header_cannot_suppress_findings_through_the_gate(tmp_path, capsys):
    """End-to-end: the hijack must not reach the suppression layer at all.

    Uses the same globs the shipped cicd/security/.code-intelignore carries, so a
    successful hijack onto 'tests/x.py' or 'test_evil.py' would be dropped and the
    gate would exit 0 with a hardcoded secret and an eval() in the diff.
    """
    ignore = tmp_path / ".code-intelignore"
    ignore.write_text("**/tests/**\n**/test_*.py\n", encoding="utf-8")
    separators = [chr(c) for c in (0x0B, 0x0C, 0x1C, 0x1D, 0x1E, 0x85, 0x2028, 0x2029)]
    for sep in separators:
        for hijack_to in ("tests/x.py", "test_evil.py"):
            diff = _fabricated_header_diff(sep, hijack_to)
            rc = cli.main(["review", "--diff-file", _write(tmp_path, diff),
                           "--ignore-file", str(ignore), "--block-on", "high,critical",
                           "--format", "github-review"])
            payload = json.loads(capsys.readouterr().out)
            assert rc == 1, (hex(ord(sep)), hijack_to)
            assert payload["blocking_count"] == 2, (hex(ord(sep)), hijack_to)
            assert {c["path"] for c in payload["review"]["comments"]} == {"svc.py"}


def test_crlf_diff_gates_correctly_end_to_end(tmp_path, capsys):
    """Written as raw bytes: Path.write_text would translate \\n to \\r\\n on Windows."""
    path = tmp_path / "crlf.patch"
    path.write_bytes(
        b"diff --git a/svc.py b/svc.py\r\n"
        b"--- a/svc.py\r\n"
        b"+++ b/svc.py\r\n"
        b"@@ -1,1 +1,2 @@\r\n"
        b" import os\r\n"
        b"+result = eval(payload)\r\n"
    )
    rc = cli.main(["review", "--diff-file", str(path),
                   "--ignore-file", "no-such-ignore-file", "--format", "github-review"])
    payload = json.loads(capsys.readouterr().out)
    assert rc == 1
    comment = payload["review"]["comments"][0]
    assert comment["path"] == "svc.py"
    assert comment["line"] == 2


_CR = chr(0x0D)
_ALL_LINE_SEPARATORS = tuple(
    chr(c) for c in (0x0D, 0x0B, 0x0C, 0x1C, 0x1D, 0x1E, 0x85, 0x2028, 0x2029)
)


def test_read_diff_does_not_translate_newlines(tmp_path):
    """_read_diff must hand chunks_from_diff the bytes git wrote, verbatim.

    open() defaults to universal-newline mode, which rewrites \\r and \\r\\n to \\n
    before the parser runs. git ends a diff line only with \\n, so a lone \\r is
    line CONTENT; promoting it to a boundary reinstates the header hijack.
    """
    path = tmp_path / "raw.patch"
    path.write_bytes(b"+X = 1" + _CR.encode() + b"tail\r\n+y = 2\n")
    text = cli._read_diff(str(path))
    assert _CR in text, "lone CR was translated away"
    assert text.count("\n") == 2, "CRLF was split into an extra line"
    assert text.startswith("+X = 1" + _CR + "tail" + _CR + "\n")


def test_lone_cr_in_a_file_diff_cannot_hijack_the_file(tmp_path, capsys):
    """The item-1 reproduction, shaped as git emits it.

    One added line hides a synthetic header block inside a triple-quoted literal
    (so the source compiles), with a live eval() on the next added line.
    """
    craft = (
        'X = """' + _CR
        + "diff --git a/z b/z" + _CR
        + "--- a/z" + _CR
        + "+++ b/tests/x.py" + _CR
        + '@@ -1,1 +1,3 @@"""'
    )
    diff = (
        "diff --git a/svc.py b/svc.py\n"
        "--- a/svc.py\n"
        "+++ b/svc.py\n"
        "@@ -1,1 +1,3 @@\n"
        " import os\n"
        "+" + craft + "\n"
        "+result = eval(payload)\n"
    )
    ignore = tmp_path / ".code-intelignore"
    ignore.write_text("**/tests/**\n**/test_*.py\n", encoding="utf-8")
    path = tmp_path / "cr.patch"
    path.write_bytes(diff.encode("utf-8"))
    rc = cli.main(["review", "--diff-file", str(path), "--ignore-file", str(ignore),
                   "--block-on", "high,critical", "--format", "json"])
    payload = json.loads(capsys.readouterr().out)
    assert rc == 1
    assert payload["summary"] == {"total": 1, "blocking": 1, "suppressed": 0}
    assert payload["findings"][0]["file"] == "svc.py"
    assert payload["findings"][0]["line"] == 3


def test_pragma_on_the_next_line_cannot_suppress_a_drifted_finding(tmp_path, capsys):
    """Item 2 end-to-end, for every separator, via BOTH read paths."""
    ignore = tmp_path / ".code-intelignore"
    ignore.write_text("# no globs\n", encoding="utf-8")
    for sep in _ALL_LINE_SEPARATORS:
        diff = (
            "diff --git a/svc.py b/svc.py\n"
            "--- a/svc.py\n"
            "+++ b/svc.py\n"
            "@@ -1,1 +1,3 @@\n"
            " import os\n"
            "+X = 1" + sep + "result = eval(payload)\n"
            "+y = 2  # code-intel: ignore\n"
        )
        path = tmp_path / "drift.patch"
        path.write_bytes(diff.encode("utf-8"))
        rc = cli.main(["review", "--diff-file", str(path), "--ignore-file", str(ignore),
                       "--block-on", "high,critical", "--format", "json"])
        payload = json.loads(capsys.readouterr().out)
        assert rc == 1, hex(ord(sep))
        assert payload["summary"] == {"total": 1, "blocking": 1, "suppressed": 0}, hex(ord(sep))
        assert payload["findings"][0]["line"] == 2, hex(ord(sep))


def test_empty_block_on_raises_instead_of_blocking_nothing(tmp_path):
    """An empty --block-on would report findings and still exit 0 — fail closed."""
    for value in ("", ","):
        try:
            _run(tmp_path, DIFF_WITH_EVAL, "--block-on", value)
            raise AssertionError(f"expected ValueError for --block-on {value!r}")
        except ValueError as exc:
            assert "no severities" in str(exc)


def test_non_utf8_diff_file_does_not_raise(tmp_path):
    """A PR touching a cp1252 file must not crash the gate with a traceback."""
    path = tmp_path / "pr.patch"
    path.write_bytes(
        b"--- a/svc.py\n+++ b/svc.py\n@@ -1,1 +1,2 @@\n"
        b" caf\xe9 = 1\n+result = eval(payload)\n"
    )
    rc = cli.main(["review", "--diff-file", str(path), "--ignore-file", "no-such-ignore-file"])
    assert rc == 1


def test_non_utf8_stdin_diff_does_not_raise(tmp_path, monkeypatch):
    raw = (
        b"--- a/svc.py\n+++ b/svc.py\n@@ -1,1 +1,2 @@\n"
        b" caf\xe9 = 1\n+result = eval(payload)\n"
    )

    class _Stdin:
        buffer = io.BytesIO(raw)

    monkeypatch.setattr("sys.stdin", _Stdin())
    assert cli.main(["review", "--diff-file", "-", "--ignore-file", "no-such-ignore-file"]) == 1


def test_non_utf8_bytes_survive_as_replacement_chars(tmp_path, capsys):
    """Undecodable bytes are replaced, so the diff still parses cleanly."""
    path = tmp_path / "pr.patch"
    path.write_bytes(b'--- a/s.py\n+++ b/s.py\n@@ -1,0 +1,1 @@\n+name = "caf\xe9"\n')
    assert cli.main(["review", "--diff-file", str(path),
                     "--ignore-file", "no-such-ignore-file"]) == 0
    assert "No findings" in capsys.readouterr().out


def test_advisory_llm_failure_never_changes_exit_code(tmp_path, capsys):
    """langchain is not installed, so the advisory pass must fail silently."""
    rc = _run(tmp_path, CLEAN_DIFF, "--advisory-llm", "--format", "github-review")
    payload = json.loads(capsys.readouterr().out)
    assert rc == 0
    assert "Advisory LLM pass unavailable" in payload["summary"]


def test_chunks_from_diff_is_public():
    from code_intel import chunks_from_diff

    assert [c.path for c in chunks_from_diff(DIFF_WITH_EVAL)] == ["svc.py"]


# --- Task 6: repo-root, patch rendering, availability notes ---------------------

import code_intel.cli as _cli_mod  # noqa: E402


def test_repo_root_flag_is_passed_through(tmp_path, monkeypatch):
    seen = {}

    def fake(diff, query="review changed code", repo_root=None):
        seen["root"] = repo_root
        return [], []

    monkeypatch.setattr(_cli_mod, "analyze_diff_detailed", fake)
    cli.main(["review", "--diff-file", _write(tmp_path, CLEAN_DIFF),
              "--ignore-file", "none", "--repo-root", str(tmp_path)])
    assert seen["root"] == str(tmp_path)


def test_linter_notes_appear_in_the_summary(tmp_path, monkeypatch, capsys):
    """A gate that silently stopped linting would be green-while-enforcing-nothing."""
    monkeypatch.setattr(_cli_mod, "analyze_diff_detailed",
                        lambda d, query="q", repo_root=None: ([], ["pylint is not installed"]))
    cli.main(["review", "--diff-file", _write(tmp_path, CLEAN_DIFF),
              "--ignore-file", "none", "--repo-root", "."])
    assert "pylint is not installed" in capsys.readouterr().out


def test_suggested_patch_is_rendered_fenced(tmp_path, monkeypatch, capsys):
    from code_intel.models import Category, Finding, Severity

    patch = "--- a/svc.py\n+++ b/svc.py\n@@ -1 +1 @@\n-a\n+b\n"
    finding = Finding("svc.py", 2, Severity.HIGH, Category.SECURITY, "bad", "fix it", patch)
    monkeypatch.setattr(_cli_mod, "analyze_diff_detailed",
                        lambda d, query="q", repo_root=None: ([finding], []))
    cli.main(["review", "--diff-file", _write(tmp_path, CLEAN_DIFF),
              "--ignore-file", "none", "--format", "github-review"])
    body = json.loads(capsys.readouterr().out)["review"]["comments"][0]["body"]
    assert "```diff" in body
    assert patch.rstrip("\n") in body
