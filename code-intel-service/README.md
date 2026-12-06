# Code Intelligence Service (RAG engine)

Importable engine (`code_intel`) that ingests a repo, retrieves relevant code, and
produces structured findings. Phase 3 of the Gambit roadmap (`PROJECT_VISION.md` §5.4).

![How a review works](../docs/images/code-review.png)

## Pipeline
`chunk_repo` (ast for `.py`, line-window fallback) → `HashingEmbedder` (deterministic,
offline) → `InMemoryVectorStore` (cosine) → `Analyzer` → `Finding[]`.

## Usage
```python
from code_intel import analyze_repo, analyze_diff
findings = analyze_repo(".", query="security review", top_k=20)
```

## Analyzer selection (env)
- `CODE_INTEL_ANALYZER=heuristic` (default) — offline pattern scanner, no keys.
- `CODE_INTEL_ANALYZER=llm` — LangChain `init_chat_model` (`LLM_PROVIDER`/`LLM_MODEL`);
  requires `pip install langchain langchain-anthropic` and an API key.

## Test
`pip install -r requirements.txt && pytest -q` — runs fully offline.

## Deferred (later slices)
Standalone FastAPI HTTP surface, provider embeddings, pgvector/Chroma backend,
VS Code extension.
