# MCP Server — Code Intelligence

Exposes the `code_intel` RAG engine as two audited MCP tools over streamable-HTTP.
Port **8002**. Phase 3 of the Gambit roadmap.

## Tools
- `analyze_repo(path=".", query="general code review", top_k=20)` — path-guarded to
  `TARGET_REPO_DIR`; returns a JSON report (`summary` + `findings[]`).
- `analyze_diff(diff, query="review changed code")` — scans added lines of a unified diff.

Every call is appended to `audit.log` (who/what/when/params/result).

## Run
`pip install -r requirements.txt && python server.py` (installs the engine editable).

## Deferred
Dockerfile + docker-compose entry and CI/CD PR-review wiring land with the
deployment-wiring slice.
