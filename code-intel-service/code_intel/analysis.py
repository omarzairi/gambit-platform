from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Protocol

from . import config
from .embeddings import get_embedder
from .ingestion import chunk_repo
from .linters import lint_files, refactor_opportunities
from .models import Category, Chunk, Finding, Severity
from .store import InMemoryVectorStore

_SECRET_RE = re.compile(
    r"(password|api_key|apikey|secret|token)\s*=\s*['\"][^'\"]+['\"]", re.IGNORECASE
)
_MARKER_RE = re.compile(r"\b(TODO|FIXME|XXX)\b")
_BARE_EXCEPT_RE = re.compile(r"except\s*:")
_SWALLOW_EXCEPT_RE = re.compile(r"except\s+\w+\s*:\s*pass")
_HUNK_RE = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@")


class Analyzer(Protocol):
    def analyze(self, chunks: list[Chunk], query: str) -> list[Finding]: ...


class HeuristicAnalyzer:
    """Offline, deterministic pattern scanner (no network)."""

    def analyze(self, chunks: list[Chunk], query: str) -> list[Finding]:
        findings: list[Finding] = []
        for chunk in chunks:
            # split("\n"), never str.splitlines(). `offset` is added to
            # start_line, so any separator splitlines() honors but the chunk's
            # producer does not would silently shift the reported line: a HIGH
            # finding could land on the NEXT added line's number, where an
            # unrelated `code-intel: ignore` pragma would suppress it, or past
            # EOF, where one invalid line makes GitHub 422 the whole inline
            # review batch. Both chunk producers join on "\n" exactly —
            # ingestion._chunk_python / _chunk_by_window build code with
            # "\n".join(...), and chunks_from_diff emits one single-line chunk
            # per added line — so "\n" is the only boundary that can be present.
            for offset, raw in enumerate(chunk.code.split("\n")):
                findings.extend(self._scan(chunk.path, chunk.start_line + offset, raw.strip()))
        return findings

    def _scan(self, path: str, line_no: int, line: str) -> list[Finding]:
        out: list[Finding] = []
        if _BARE_EXCEPT_RE.match(line) or _SWALLOW_EXCEPT_RE.match(line):
            out.append(Finding(path, line_no, Severity.MEDIUM, Category.ERROR_HANDLING,
                               "Bare or silently-swallowed except hides errors.",
                               "Catch a specific exception and log or handle it."))
        if "eval(" in line or "exec(" in line:
            out.append(Finding(path, line_no, Severity.HIGH, Category.SECURITY,
                               "Use of eval/exec can execute arbitrary code.",
                               "Replace with a safe parser or explicit dispatch."))
        if _SECRET_RE.search(line):
            out.append(Finding(path, line_no, Severity.HIGH, Category.SECURITY,
                               "Possible hardcoded secret.",
                               "Load from environment or a secret manager."))
        if _MARKER_RE.search(line):
            out.append(Finding(path, line_no, Severity.LOW, Category.MAINTAINABILITY,
                               "Unresolved TODO/FIXME marker.", None))
        return out


class LLMAnalyzer:
    """Real analyzer using the pluggable LangChain chat model (lazy import)."""

    def __init__(self, provider: str, model: str) -> None:
        self.provider = provider
        self.model = model

    def analyze(self, chunks: list[Chunk], query: str) -> list[Finding]:
        from langchain.chat_models import init_chat_model

        llm = init_chat_model(self.model, model_provider=self.provider)
        context = "\n\n".join(
            f"# {c.path}:{c.start_line} ({c.symbol})\n{c.code}" for c in chunks
        )
        resp = llm.invoke(_build_prompt(query, context))
        content = resp.content if hasattr(resp, "content") else str(resp)
        return _parse_findings(content if isinstance(content, str) else str(content))


def _build_prompt(query: str, context: str, lint_context: str = "") -> str:
    extra = ""
    if lint_context:
        extra = (
            "\n\nSTATIC ANALYSIS (from Pylint/ESLint on these files — use it as "
            "evidence, and do not simply restate it):\n" + lint_context
        )
    return (
        "You are a senior code reviewer. Analyze the following code for bugs, "
        "security issues, and code smells.\n"
        f"Focus: {query}\n\n"
        "Return ONLY a JSON array of objects with keys: file, line, severity "
        "(low|medium|high|critical), category (security|error-handling|"
        "maintainability|performance|correctness), explanation, suggested_fix, "
        "suggested_patch (a unified diff, or null).\n\n"
        f"CODE:\n{context}{extra}"
    )


def _to_severity(value: Any) -> Severity:
    try:
        return Severity(str(value).lower())
    except ValueError:
        return Severity.LOW


def _to_category(value: Any) -> Category:
    try:
        return Category(str(value).lower().replace("_", "-"))
    except ValueError:
        return Category.CORRECTNESS


def _parse_findings(text: str) -> list[Finding]:
    start, end = text.find("["), text.rfind("]")
    if start == -1 or end == -1 or end < start:
        return []
    try:
        raw = json.loads(text[start:end + 1])
    except json.JSONDecodeError:
        return []
    findings: list[Finding] = []
    for item in raw:
        try:
            findings.append(Finding(
                file=str(item["file"]),
                line=int(item.get("line", 0)),
                severity=_to_severity(item.get("severity")),
                category=_to_category(item.get("category")),
                explanation=str(item.get("explanation", "")),
                suggested_fix=item.get("suggested_fix"),
                suggested_patch=item.get("suggested_patch"),
                source="llm",
            ))
        except (KeyError, TypeError, ValueError):
            continue
    return findings


def get_analyzer() -> Analyzer:
    name = config.analyzer_name()
    if name == "heuristic":
        return HeuristicAnalyzer()
    if name == "llm":
        return LLMAnalyzer(config.llm_provider(), config.llm_model())
    raise ValueError(f"Unsupported analyzer: {name!r}")


def analyze_repo(path: str, query: str = "general code review", top_k: int = 20) -> list[Finding]:
    chunks = chunk_repo(path)
    if not chunks:
        return []
    embedder = get_embedder()
    store = InMemoryVectorStore()
    store.add(chunks, embedder.embed([c.code for c in chunks]))
    query_vec = embedder.embed([query])[0]
    retrieved = [c for c, _ in store.search(query_vec, top_k)]
    findings = list(get_analyzer().analyze(retrieved, query))
    # Retrieval already narrowed to top_k, so only those files are linted.
    lint_findings, _notes = lint_files(sorted({c.path for c in retrieved}), path)
    findings.extend(lint_findings)
    return findings


def analyze_diff_detailed(diff: str, query: str = "review changed code", repo_root=None) -> tuple:
    """Analyze a unified diff. Returns (findings, notes).

    `repo_root` is optional because linters need real files and a diff has none — it
    carries added lines, not file contents. Without a root this is exactly the original
    behavior: heuristics over added lines, no filesystem access.

    Linter diagnostics are filtered to the added-line set. Linting a changed file also
    surfaces PRE-EXISTING problems on untouched lines, and reporting those would fail a
    PR for code its author never wrote.
    """
    chunks = chunks_from_diff(diff)
    if not chunks:
        return [], []
    findings = list(get_analyzer().analyze(chunks, query))
    notes: list = []
    if repo_root is not None:
        added = {(c.path, c.start_line) for c in chunks}
        root = Path(repo_root)
        files = sorted({c.path for c in chunks if (root / c.path).is_file()})
        lint_findings, notes = lint_files(files, root)
        findings.extend(f for f in lint_findings if (f.file, f.line) in added)
    return findings, notes


def analyze_diff(diff: str, query: str = "review changed code", repo_root=None) -> list[Finding]:
    """Findings-only wrapper; callers wanting linter availability use the detailed form."""
    findings, _notes = analyze_diff_detailed(diff, query, repo_root)
    return findings


def chunks_from_diff(diff: str) -> list[Chunk]:
    """Split a unified diff into one single-line Chunk per added line.

    INVARIANT relied on by cli._line_lookup: exactly one Chunk is emitted per
    added line, and it spans that one line only, so Chunk.start_line always
    equals the line reported on the resulting Finding. _line_lookup keys
    (file, line) -> source text off that identity to run the inline
    `code-intel: ignore` pragma check. If chunks ever became multi-line, the
    keys would stop matching and pragma suppression would silently stop working.

    Header parsing is deliberately context-aware. An *added* line whose content
    begins with "++ " is emitted by git as "+" + "++ " = "+++ ", which is
    indistinguishable from a file header by prefix alone. Treating it as a header
    would hijack current_file for the rest of the hunk, and a hijacked value that
    matched an ignore glob would silently reclassify every later finding as
    suppressed — disarming the gate. So "+++ " is a header only when BOTH hold:

      1. we are not inside a hunk (a "+" inside a hunk is always content), and
      2. the previous line was the paired "--- " header.

    Real headers always satisfy both. What makes that guard hold is the split
    below: the diff is broken on "\\n" ONLY, matching the one byte git actually
    uses to terminate a diff line, with a trailing "\\r" stripped for CRLF
    diffs. str.splitlines() must NOT be used here. It also breaks on eight
    separators git never emits as line boundaries — \\v \\f \\x1c \\x1d \\x1e
    \\x85 U+2028 U+2029 — so a SINGLE added line containing one of them would be
    torn into several pseudo-lines, letting that one line fabricate a whole
    synthetic header block: a fake "diff --git" to clear in_hunk, a fake "--- a/z"
    to set the paired-header state, then "+++ b/tests/x.py" to hijack
    current_file onto an ignore-globbed path — satisfying both halves of the
    guard at once and disarming the gate. The same trick could fabricate a "@@"
    header and report a comment at line 900 of a 3-line file, which makes GitHub
    reject the whole inline review batch with a 422. So the invariant is not "git
    never writes content outside a hunk" (true of git, and irrelevant if the
    parser invents positions git never wrote) but "the parser only recognizes
    line boundaries that git actually wrote". \\f is worth noting beyond
    adversarial input: form feeds appear in real source as page separators.

    Hunk state is cleared only by a "diff --git" line (the start of the next
    file's header block) and deliberately NOT by a "--- " line: a removed line
    reading "-- x" also renders as "--- x", so clearing on it would hand back the
    same hijack from inside a hunk. The cost is that a multi-file diff lacking
    "diff --git" lines (not something git or `gh pr diff` produces) attributes
    later files' lines to the first file. An unrecognized header leaves
    current_file as "unknown", which matches no ignore glob — so the degraded
    path fails toward reporting, not suppressing.
    """
    chunks: list[Chunk] = []
    current_file = "unknown"
    new_line = 0
    in_hunk = False
    prev = ""
    # Split on "\n" only — never str.splitlines(). See the docstring: splitlines
    # breaks on separators git never emits, which lets one added line fabricate
    # a synthetic header block and hijack current_file.
    for line in (raw.rstrip("\r") for raw in diff.split("\n")):
        if line.startswith("diff --git"):
            in_hunk = False
        elif line.startswith("+++ ") and not in_hunk and prev.startswith("--- "):
            path = line[4:].strip()
            current_file = path[2:] if path.startswith("b/") else path
        elif line.startswith("@@"):
            match = _HUNK_RE.match(line)
            new_line = int(match.group(1)) if match else 0
            in_hunk = True
        elif line.startswith("+"):
            chunks.append(Chunk(current_file, "diff", new_line, new_line, line[1:]))
            new_line += 1
        elif line.startswith("-"):
            pass  # removed lines do not exist in the new file
        elif line.startswith("\\"):
            # "\ No newline at end of file" is a marker, not file content.
            # Counting it would report every later added line in the hunk one
            # line too high, and one wrong line makes GitHub reject the entire
            # inline review batch with a 422 — dropping all inline comments.
            pass
        else:
            new_line += 1
        prev = line
    return chunks


def get_refactor_suggestion(path: str, symbol: str | None = None) -> list[Finding]:
    """Refactor opportunities for one file.

    Offline this is Pylint's R category — literally the refactor category — so the tool
    stays useful with no key configured, which keeps the offline-by-default rule intact.
    With CODE_INTEL_ANALYZER=llm it additionally asks the model for prose plus a unified
    diff in suggested_patch.
    """
    target = Path(path)
    if not target.is_file():
        return []
    result = refactor_opportunities(target.name, target.parent, symbol)
    findings = list(result.findings)
    if config.analyzer_name() != "llm":
        return findings
    try:
        text = target.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return findings
    chunk = Chunk(path=target.name, symbol=symbol or target.stem,
                  start_line=1, end_line=len(text.split("\n")), code=text)
    try:
        findings.extend(get_analyzer().analyze([chunk], "suggest refactors"))
    except Exception:
        # Advisory: a model failure must never make the tool useless.
        pass
    return findings
