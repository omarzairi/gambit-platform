from __future__ import annotations

import numpy as np
from code_intel.embeddings import HashingEmbedder, get_embedder


def test_hashing_embedder_is_deterministic_and_normalized():
    emb = HashingEmbedder(dim=64)
    v1 = emb.embed(["def foo(): return bar"])
    v2 = emb.embed(["def foo(): return bar"])
    assert v1.shape == (1, 64)
    assert np.allclose(v1, v2)
    assert np.isclose(np.linalg.norm(v1[0]), 1.0)


def test_hashing_embedder_handles_empty_text():
    emb = HashingEmbedder(dim=32)
    v = emb.embed([""])
    assert v.shape == (1, 32)
    assert np.linalg.norm(v[0]) == 0.0  # no tokens -> zero vector, no divide-by-zero


def test_get_embedder_defaults_to_hashing(monkeypatch):
    monkeypatch.delenv("CODE_INTEL_EMBEDDER", raising=False)
    assert isinstance(get_embedder(), HashingEmbedder)


def test_get_embedder_rejects_unknown(monkeypatch):
    monkeypatch.setenv("CODE_INTEL_EMBEDDER", "bogus")
    try:
        get_embedder()
        raise AssertionError("expected ValueError")
    except ValueError:
        pass
