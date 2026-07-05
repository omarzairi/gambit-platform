from __future__ import annotations

import numpy as np
from code_intel.models import Chunk
from code_intel.store import InMemoryVectorStore


def _chunk(name: str) -> Chunk:
    return Chunk(path=f"{name}.py", symbol=name, start_line=1, end_line=1, code=name)


def test_search_returns_nearest_by_cosine():
    store = InMemoryVectorStore()
    chunks = [_chunk("a"), _chunk("b")]
    vectors = np.array([[1.0, 0.0], [0.0, 1.0]], dtype=np.float32)
    store.add(chunks, vectors)
    results = store.search(np.array([0.9, 0.1], dtype=np.float32), k=1)
    assert len(results) == 1
    assert results[0][0].symbol == "a"


def test_search_k_is_clamped_and_empty_store_is_safe():
    store = InMemoryVectorStore()
    assert store.search(np.array([1.0, 0.0], dtype=np.float32), k=5) == []
    store.add([_chunk("a")], np.array([[1.0, 0.0]], dtype=np.float32))
    assert len(store.search(np.array([1.0, 0.0], dtype=np.float32), k=99)) == 1


def test_add_rejects_length_mismatch():
    store = InMemoryVectorStore()
    try:
        store.add([_chunk("a")], np.zeros((2, 2), dtype=np.float32))
        raise AssertionError("expected ValueError")
    except ValueError:
        pass
