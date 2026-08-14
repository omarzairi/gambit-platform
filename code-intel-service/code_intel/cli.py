"""Command-line entry point for the code-intel engine.

Owns argument parsing, stdout, and the process exit status; analysis and
suppression logic live in analysis.py / suppress.py. The exit code IS the CI
gate — 1 when a blocking finding survives suppression, 0 otherwise. Nothing
here imports anything GitHub-specific: the workflow owns all API interaction,
which keeps this module testable offline.
"""
from __future__ import annotations

import argparse
import json
import sys

from . import config as engine_config
from . import suppress
from .analysis import LLMAnalyzer, analyze_diff_detailed, chunks_from_diff
from .models import Severity

MARKER = "<!-- gambit-code-intel-review -->"
DEFAULT_BLOCK_ON = "high,critical"

_SEVERITY_RANK = {
    Severity.CRITICAL: 0,
    Severity.HIGH: 1,
    Severity.MEDIUM: 2,
    Severity.LOW: 3,
}


def _parse_block_on(value: str) -> set:
    """Parse 'high,critical' into a set of Severity. Raises on an unknown name.

    Failing loudly matters: a typo that silently blocked nothing would make the
    gate look green while enforcing nothing.
    """
    out = set()
    for part in value.split(","):
        name = part.strip().lower()
        if not name:
            continue
        try:
            out.add(Severity(name))
        except ValueError as exc:
            valid = ", ".join(s.value for s in Severity)
            raise ValueError(f"unknown severity in --block-on: {name!r} (expected: {valid})") from exc
    if not out:
        # An empty set would report high findings and still exit 0 — the gate
        # would look green while enforcing nothing, which is the exact failure
        # this function exists to prevent. Fail closed.
        valid = ", ".join(s.value for s in Severity)
        raise ValueError(f"--block-on named no severities: {value!r} (expected one or more of: {valid})")
    return out


def _read_diff(path: str) -> str:
    """Read a unified diff, tolerating bytes that are not valid UTF-8.

    A PR that touches a cp1252/latin-1 text file makes `gh pr diff` emit raw
    undecodable bytes. Raising UnicodeDecodeError here would give the developer a
    traceback and no explanation: the payload file would be empty, so both
    comment steps would fail too. A malformed diff must never be a hard error —
    the same hardening suppress.load() already has — so undecodable bytes are
    replaced. At worst a mojibake line yields a slightly odd quoted snippet.

    newline="" is load-bearing, not cosmetic. Without it `open` defaults to
    universal-newline mode, which rewrites every "\\r" and "\\r\\n" to "\\n"
    BEFORE chunks_from_diff sees a byte. git only ever ends a diff line with
    "\\n", so a lone "\\r" is ordinary line CONTENT to git — but universal
    newlines promote it to a line boundary, letting one added line fabricate a
    synthetic header block and hijack the file path exactly as str.splitlines()
    did. It also made chunks_from_diff's rstrip("\\r") dead code on this path.
    Reading the bytes verbatim is what makes "split on \\n only" true end to end;
    the stdin branch below already does, because it decodes raw bytes itself.
    """
    if path == "-":
        buffer = getattr(sys.stdin, "buffer", None)
        if buffer is not None:
            return buffer.read().decode("utf-8", errors="replace")
        return sys.stdin.read()
    with open(path, encoding="utf-8", errors="replace", newline="") as fh:
        return fh.read()


def _line_lookup(diff: str) -> dict:
    """Map (file, line) -> source text, for the inline-pragma check."""
    return {(c.path, c.start_line): c.code for c in chunks_from_diff(diff)}


def _sorted(findings: list) -> list:
    return sorted(findings, key=lambda f: (_SEVERITY_RANK[f.severity], f.file, f.line))


def _comment_body(finding) -> str:
    body = f"**{finding.severity.value} · {finding.category.value}** — {finding.explanation}"
    if finding.suggested_fix:
        body += f"\n\n*Suggested:* {finding.suggested_fix}"
    if finding.suggested_patch:
        # Fenced, never inline: a raw diff inline renders as broken markdown.
        body += "\n\n```diff\n" + finding.suggested_patch.rstrip("\n") + "\n```"
    return body


def _review_comments(findings: list) -> list:
    return [
        {"path": f.file, "line": f.line, "side": "RIGHT", "body": _comment_body(f)}
        for f in _sorted(findings)
    ]


def _bullet(finding) -> str:
    return (
        f"- `{finding.file}:{finding.line}` **{finding.severity.value}** "
        f"({finding.category.value}) — {finding.explanation}"
    )


def _summary(kept, dropped, blockers, llm_findings, llm_note, lint_notes=()) -> str:
    lines = [MARKER, "", "## Code-intel review", ""]
    if kept:
        counts = {}
        for finding in kept:
            counts[finding.severity.value] = counts.get(finding.severity.value, 0) + 1
        breakdown = ", ".join(f"{count} {name}" for name, count in sorted(counts.items()))
        lines.append(f"**{len(kept)} finding(s)** on changed lines — {breakdown}.")
        lines.append("")
        lines.extend(_bullet(f) for f in _sorted(kept))
    else:
        lines.append("No findings on the changed lines.")
    if blockers:
        lines += ["", f"**{len(blockers)} blocking finding(s)** — this check fails."]
    if dropped:
        lines += [
            "",
            f"<sub>{len(dropped)} finding(s) suppressed by `.code-intelignore` "
            "or an inline `code-intel: ignore` pragma.</sub>",
        ]
    if llm_findings:
        lines += ["", "### Advisory (LLM) — does not affect this check", ""]
        lines.extend(_bullet(f) for f in _sorted(llm_findings))
    if llm_note:
        lines += ["", f"<sub>{llm_note}</sub>"]
    if lint_notes:
        # Surfaced, never silent: a gate that quietly stopped linting would report
        # green while enforcing less than it appears to.
        lines += ["", "### Analyzer availability", ""]
        lines.extend(f"- {note}" for note in lint_notes)
    return "\n".join(lines)


def _llm_advisory(diff: str) -> tuple:
    """Best-effort LLM pass. Returns (findings, note) and never raises.

    Advisory only: a missing key, absent langchain, or a rate limit must never
    turn a clean diff red.
    """
    try:
        analyzer = LLMAnalyzer(engine_config.llm_provider(), engine_config.llm_model())
        return analyzer.analyze(chunks_from_diff(diff), "review changed code"), ""
    except Exception as exc:
        return [], f"Advisory LLM pass unavailable: {exc}"


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="code_intel", description="Code-intel analysis for CI."
    )
    sub = parser.add_subparsers(dest="command", required=True)
    review = sub.add_parser("review", help="Analyze a unified diff and emit a report.")
    review.add_argument("--diff-file", required=True, help="Unified diff path, or - for stdin.")
    review.add_argument("--ignore-file", default=suppress.DEFAULT_IGNORE_FILE)
    review.add_argument(
        "--repo-root",
        default=None,
        help="Repo root for linters. Without it, only the offline heuristics run.",
    )
    review.add_argument("--block-on", default=DEFAULT_BLOCK_ON)
    review.add_argument(
        "--format", dest="fmt", choices=("json", "github-review", "text"), default="text"
    )
    review.add_argument(
        "--advisory-llm",
        action="store_true",
        help="Add a non-blocking LLM pass (needs an API key and langchain).",
    )
    return parser


def main(argv=None) -> int:
    args = _build_parser().parse_args(argv)
    block_on = _parse_block_on(args.block_on)
    diff = _read_diff(args.diff_file)

    findings, lint_notes = analyze_diff_detailed(diff, repo_root=args.repo_root)
    kept, dropped = suppress.apply(findings, suppress.load(args.ignore_file), _line_lookup(diff))
    blockers = suppress.blocking(kept, block_on)

    llm_findings, llm_note = ([], "")
    if args.advisory_llm:
        llm_findings, llm_note = _llm_advisory(diff)

    summary = _summary(kept, dropped, blockers, llm_findings, llm_note, lint_notes)

    if args.fmt == "github-review":
        print(json.dumps(
            {
                "review": {"event": "COMMENT", "comments": _review_comments(kept)},
                "summary": summary,
                "blocking_count": len(blockers),
            },
            indent=2,
        ))
    elif args.fmt == "json":
        print(json.dumps(
            {
                "summary": {
                    "total": len(kept),
                    "blocking": len(blockers),
                    "suppressed": len(dropped),
                },
                "findings": [f.to_dict() for f in _sorted(kept)],
            },
            indent=2,
        ))
    else:
        print(summary)

    return 1 if blockers else 0
