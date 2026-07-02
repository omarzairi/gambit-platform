# MCP Server — CI/CD Control

Wraps the GitHub Actions REST API as MCP tools so the agent can drive and report
on pipelines. Same pattern as `infra-server`: FastMCP over streamable-HTTP
(`:8001`, `/mcp`), every call appended to `audit.log`.

| Tool | GitHub API | Purpose |
|------|-----------|---------|
| `trigger_pipeline(workflow="ci.yml", ref="main")` | `workflow_dispatch` | start a run |
| `get_pipeline_status(run_id=0)` | `actions/runs` | latest/specific run + conclusion |
| `get_scan_report(run_id=0)` | `actions/runs/{id}/jobs` + `/artifacts` | security jobs' pass/fail + artifacts |

All tools are read/trigger only (non-destructive) — the Agent Core does not gate
them (only Terraform apply/destroy are gated).

## Configuration (env)

| Var | Purpose |
|-----|---------|
| `GITHUB_TOKEN` | fine-grained PAT with `actions:read/write` on the repo |
| `GITHUB_REPO` | `owner/repo` |
| `CICD_MCP_HOST` / `CICD_MCP_PORT` | bind address (default `0.0.0.0:8001`) |

## Test

    pip install -r requirements.txt
    pytest        # httpx + filesystem mocked; no network/token needed
