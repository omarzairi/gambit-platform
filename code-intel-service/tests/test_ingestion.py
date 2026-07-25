from __future__ import annotations

from code_intel.ingestion import chunk_repo


def test_chunks_python_by_function_and_class(tmp_path):
    (tmp_path / "m.py").write_text(
        "import os\n\n\ndef foo():\n    return 1\n\n\nclass Bar:\n    def baz(self):\n        return 2\n",
        encoding="utf-8",
    )
    chunks = chunk_repo(tmp_path)
    by_symbol = {c.symbol: c for c in chunks}
    assert set(by_symbol) == {"foo", "Bar"}
    assert by_symbol["foo"].start_line == 4
    assert by_symbol["foo"].end_line == 5
    assert by_symbol["Bar"].path == "m.py"


def test_non_python_uses_line_window_fallback(tmp_path):
    (tmp_path / "a.ts").write_text("const x = 1;\nconst y = 2;\n", encoding="utf-8")
    chunks = chunk_repo(tmp_path)
    assert len(chunks) == 1
    assert chunks[0].start_line == 1
    assert chunks[0].end_line == 2


def test_skips_vendored_dirs_and_unknown_extensions(tmp_path):
    (tmp_path / "node_modules").mkdir()
    (tmp_path / "node_modules" / "dep.js").write_text("var a=1;\n", encoding="utf-8")
    (tmp_path / "notes.txt").write_text("hello\n", encoding="utf-8")
    (tmp_path / "keep.py").write_text("def q():\n    return 0\n", encoding="utf-8")
    chunks = chunk_repo(tmp_path)
    assert [c.path for c in chunks] == ["keep.py"]


def test_nested_paths_use_posix_separators(tmp_path):
    """Chunk.path feeds Finding.file in the MCP JSON report, which agents match
    against git/GitHub paths — so it must be POSIX on every platform, not OS-native."""
    nested = tmp_path / "pkg" / "deep"
    nested.mkdir(parents=True)
    (nested / "m.py").write_text("def foo():\n    return 1\n", encoding="utf-8")
    chunks = chunk_repo(tmp_path)
    assert [c.path for c in chunks] == ["pkg/deep/m.py"]


def test_empty_repo_returns_empty(tmp_path):
    assert chunk_repo(tmp_path) == []
