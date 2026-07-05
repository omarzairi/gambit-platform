from __future__ import annotations

import os
import re
import zlib
from typing import Protocol

import numpy as np

_TOKEN_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
DEFAULT_DIM = 256


class Embedder(Protocol):
    def embed(self, texts: list[str]) -> np.ndarray: ...


class HashingEmbedder:
    """Deterministic, network-free embedder: hashed bag-of-tokens, L2-normalized."""

    def __init__(self, dim: int = DEFAULT_DIM) -> None:
        self.dim = dim

    def embed(self, texts: list[str]) -> np.ndarray:
        vectors = np.zeros((len(texts), self.dim), dtype=np.float32)
        for i, text in enumerate(texts):
            for token in _TOKEN_RE.findall(text.lower()):
                bucket = zlib.crc32(token.encode("utf-8")) % self.dim
                vectors[i, bucket] += 1.0
        norms = np.linalg.norm(vectors, axis=1, keepdims=True)
        norms[norms == 0] = 1.0
        return vectors / norms


def get_embedder() -> Embedder:
    name = os.getenv("CODE_INTEL_EMBEDDER", "hashing")
    if name == "hashing":
        return HashingEmbedder(dim=int(os.getenv("CODE_INTEL_EMBED_DIM", str(DEFAULT_DIM))))
    raise ValueError(f"Unsupported embedder: {name!r}")
