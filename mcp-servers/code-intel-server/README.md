# MCP Server — Code Intelligence

Exposes the `code_intel` RAG engine as two audited MCP tools over streamable-HTTP.
Port **8002**. Phase 3 of the Gambit roadmap.

## Tools
- `analyze_repo(path=".", query="general code review", top_k=20)` — path-guarded to
  `TARGET_REPO_DIR`; returns a JSON report (`summary` + `findings[]`).
- `analyze_diff(diff, query="review changed code")` — scans added lines of a unified diff.

Every call is appended to `audit.log` (who/what/when/params/result).

## Run

Locally (the engine is a separate package and must be installed explicitly):
```bash
pip install -e ../../code-intel-service -r requirements.txt
python server.py
```

As a container — note the **repo-root build context**, needed because the image
also copies `code-intel-service/`:
```bash
docker build -f mcp-servers/code-intel-server/Dockerfile -t gambit-code-intel-server .
docker run -p 8002:8002 -v "$PWD:/workspace:ro" gambit-code-intel-server
```
Or `docker compose up code-intel-server`. Mount the repo to analyze at
`/workspace`; `TARGET_REPO_DIR` defaults to it and `analyze_repo` refuses paths
that escape it.
