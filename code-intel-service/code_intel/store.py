from __future__ import annotations

from typing import Protocol

import numpy as np

from .models import Chunk


class VectorStore(Protocol):
    def add(self, chunks: list[Chunk], vectors: np.ndarray) -> None: ...
    def search(self, query_vector: np.ndarray, k: int) -> list[tuple[Chunk, float]]: ...


class InMemoryVectorStore:
    """Cosine-similarity store (vectors are pre-normalized, so dot == cosine)."""

    def __init__(self) -> None:
        self._chunks: list[Chunk] = []
        self._vectors: np.ndarray | None = None

    def add(self, chunks: list[Chunk], vectors: np.ndarray) -> None:
        if len(chunks) != len(vectors):
            raise ValueError("chunks and vectors length mismatch")
        self._chunks.extend(chunks)
        self._vectors = vectors if self._vectors is None else np.vstack([self._vectors, vectors])

    def search(self, query_vector: np.ndarray, k: int) -> list[tuple[Chunk, float]]:
        if self._vectors is None or not self._chunks:
            return []
        scores = self._vectors @ query_vector.reshape(-1)
        k = max(1, min(k, len(self._chunks)))
        top_idx = np.argsort(scores)[::-1][:k]
        return [(self._chunks[i], float(scores[i])) for i in top_idx]
