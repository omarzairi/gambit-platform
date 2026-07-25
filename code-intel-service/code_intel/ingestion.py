from __future__ import annotations

import ast
from collections.abc import Iterator
from pathlib import Path

from .models import Chunk

CODE_EXTENSIONS = {".py", ".js", ".ts", ".tsx", ".jsx", ".go", ".java", ".rb"}
SKIP_DIRS = {".git", "node_modules", ".venv", "venv", "__pycache__", "dist", "build", ".terraform"}
MAX_FILE_BYTES = 512 * 1024
FALLBACK_WINDOW = 60


def chunk_repo(root: str | Path) -> list[Chunk]:
    """Walk a repo and return code chunks (py by func/class, others by line window)."""
    root_path = Path(root)
    chunks: list[Chunk] = []
    for path in _iter_code_files(root_path):
        # POSIX-normalized: this becomes Finding.file in the MCP report, and callers
        # match it against git/GitHub paths, which always use forward slashes.
        rel = path.relative_to(root_path).as_posix()
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        if path.suffix == ".py":
            chunks.extend(_chunk_python(rel, text))
        else:
            chunks.extend(_chunk_by_window(rel, text))
    return chunks


def _iter_code_files(root: Path) -> Iterator[Path]:
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        if path.suffix not in CODE_EXTENSIONS:
            continue
        try:
            if path.stat().st_size > MAX_FILE_BYTES:
                continue
        except OSError:
            continue
        yield path


def _split_lines(text: str) -> list[str]:
    """Split source into lines on "\\n" only — never str.splitlines().

    `ast` assigns node.lineno counting "\\n" only, so honoring any separator
    splitlines() also breaks on (\\f, \\v, \\x1c-\\x1e, \\x85, U+2028, U+2029)
    would make this list disagree with ast's numbering and misalign every
    lines[start-1:end] slice after it, reporting findings at the wrong line. \\f
    is the realistic case: form feeds appear in source as page separators.

    A single trailing "" left by the file's final newline is dropped, which is
    what splitlines() did and what keeps end_line equal to the last real line.
    """
    lines = text.split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    return lines


def _chunk_python(rel: str, text: str) -> list[Chunk]:
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return _chunk_by_window(rel, text)
    lines = _split_lines(text)
    chunks: list[Chunk] = []
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            start = node.lineno
            end = node.end_lineno or start
            chunks.append(
                Chunk(path=rel, symbol=node.name, start_line=start, end_line=end,
                      code="\n".join(lines[start - 1:end]))
            )
    return chunks or _chunk_by_window(rel, text)


def _chunk_by_window(rel: str, text: str) -> list[Chunk]:
    lines = _split_lines(text)
    if not lines:
        return []
    chunks: list[Chunk] = []
    for i in range(0, len(lines), FALLBACK_WINDOW):
        window = lines[i:i + FALLBACK_WINDOW]
        start = i + 1
        end = i + len(window)
        chunks.append(
            Chunk(path=rel, symbol=f"lines:{start}-{end}", start_line=start, end_line=end,
                  code="\n".join(window))
        )
    return chunks
