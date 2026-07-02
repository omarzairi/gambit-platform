# Phase 2 Design — CI/CD & Security (slice A + B)

> **Status:** Approved design (spec). Precedes the implementation plan.
> **Date:** 2026-07-02
> **Scope:** Vision §5.3 (Module C) + §10 Phase 2, sliced to A + B (see below).

## Context

Phase 1 delivered the foundations: Azure Terraform modules, an Infra MCP server
wrapping Terraform, and a LangGraph Agent Core with a human-in-the-loop gate
(see `docs/ARCHITECTURE.md`). Phase 2 hardens delivery: it adds a security-gated
CI pipeline and a second MCP server so the agent can drive and report on CI/CD.

Vision Phase 2 spans three semi-independent subsystems. We deliberately slice it:

- **A — Security-gated CI** (this cycle)
- **B — CI/CD MCP server + agent integration** (this cycle)
- **C — ArgoCD GitOps deploy + Kyverno admission policies** (deferred: needs a
  live, billing AKS cluster and is the hardest to demo)

## Goals & success criteria

- A pull request that introduces a secret or a HIGH/CRITICAL vulnerability is
  **caught and fails CI** (vision §11).
- The agent can trigger a pipeline and report its status / scan results through
  MCP tools — extending the "one AI agent operates the platform" thesis.
- CI stays **green without any cloud account**: cloud-dependent steps (ACR push,
  Cosign signing) are conditional on secrets being present.

## Decisions (locked)

| Decision | Choice | Rationale |
|----------|--------|-----------|
| Scope | A + B; defer C | Cloud-free, demoable now; C needs live AKS |
| Static analysis / quality | Semgrep (SAST) + ruff + pytest `--cov`; **defer SonarQube** | SonarQube needs an external server; SonarCloud free tier targets public repos |
| Gate strictness | **Block** on high severity | Trivy HIGH+CRITICAL, any Gitleaks secret, Semgrep error-severity; SBOM + Cosign informational |
| Image + registry | Build + Trivy-scan in CI; **conditional** ACR push + Cosign | Green without ACR; wired for when ACR exists |
| MCP tools this slice | `trigger_pipeline`, `get_pipeline_status`, `get_scan_report` | Defer `approve_deploy` until the deploy stage (C) exists |
| Image job targets | Build + scan **both** existing images (agent-core, infra-server) | Only images that exist today |

## Component A — Security-gated CI

### `ci.yml` (existing, extended)
Keep build + test. Add:
- **ruff** lint step (code quality).
- **pytest `--cov`** for coverage on both Python components.

### `security.yml` (new)
Runs on `push` and `pull_request`. Blocking jobs (fail the build on findings):

| Job | Tool | Blocking condition |
|-----|------|--------------------|
| `secrets` | Gitleaks (pinned binary — no license concern on a personal account) | any detected secret |
| `sast` | Semgrep (`scan --config auto --error`) | error-severity findings |
| `deps` | Trivy `fs` (Python deps / filesystem) | HIGH, CRITICAL |
| `iac` | Trivy `config` over `infra/` | HIGH, CRITICAL misconfig |
| `image` | `docker build` (agent-core + infra-server) → Trivy `image` | HIGH, CRITICAL |
| `sbom` | Syft (SBOM uploaded as an artifact) | informational (non-blocking) |
| `sign-push` | Cosign sign + push to ACR | **conditional**: runs only when `ACR_*` secrets are present; otherwise skipped (green) |

Trivy severities configured via `severity: CRITICAL,HIGH` + `exit-code: 1`.

### Scanner config — `cicd/security/`
- `.gitleaks.toml` — allowlist for known-safe patterns (e.g. `.env.example` placeholders).
- `.trivyignore` — accepted findings, each with a justification comment.
- Semgrep uses `--config auto` (no committed ruleset needed initially).

## Component B — CI/CD MCP server (`mcp-servers/cicd-server/`)

Mirrors the proven `infra-server` structure:

- `server.py` — `FastMCP("gambit-cicd", host, port=8001)`, streamable-HTTP at `/mcp`.
- `github_client.py` — thin wrapper over the GitHub REST API using `httpx` + a
  `GITHUB_TOKEN`; never shells out.
- `audit.py` — one JSON line per tool call (reused pattern).
- `config.py` — dotenv; `GITHUB_TOKEN`, `GITHUB_REPO` (`owner/repo`), host/port,
  audit path.
- `Dockerfile`, `requirements.txt`, `.dockerignore`, `conftest.py`, `tests/`,
  `README.md`.

### Tools (all non-destructive → not human-gated)

| Tool | GitHub API | Returns |
|------|-----------|---------|
| `trigger_pipeline(workflow, ref="main")` | `POST …/actions/workflows/{workflow}/dispatches` | confirmation |
| `get_pipeline_status(run_id=None)` | `GET …/actions/runs` (latest or specific) | run status/conclusion + per-job conclusions |
| `get_scan_report(run_id=None)` | `GET …/actions/runs/{id}/jobs` + `…/artifacts` | security jobs' pass/fail + artifact links, summarized |

Errors (bad token, missing repo, HTTP errors) are captured and returned as
readable strings; every call is audited.

## Component — Agent Core wiring

- `mcp_client/client.py` connects to **both** servers through one
  `MultiServerMCPClient`: `infra` (streamable-HTTP, `MCP_INFRA_URL`) + `cicd`
  (streamable-HTTP, `CICD_MCP_URL`).
- The agent gains the three CI/CD tools automatically. `route_after_agent` is
  unchanged: only `terraform_apply`/`terraform_destroy` are gated; CI/CD tools
  flow straight to the `tools` node.
- System prompt updated to mention CI/CD abilities (trigger/report pipelines).
- `.env.example` gains `GITHUB_TOKEN`, `GITHUB_REPO`, `CICD_MCP_URL`.
- `docker-compose.yml` gains a `cicd-server` service (:8001) and passes
  `CICD_MCP_URL=http://cicd-server:8001/mcp` to `agent-core`.

## Testing & method (superpowers)

- **TDD** for the cicd-server: unit tests mocking `httpx` for `trigger_pipeline`,
  `get_pipeline_status`, `get_scan_report`; audit-line shape tests. Follows the
  infra-server test pattern (component-root `conftest.py`, mocked I/O).
- **Agent test**: assert CI/CD tool calls route to `tools` (not `human_gate`).
- The new workflows validate themselves by running on the push.
- Wrap up with **requesting-code-review** and **verification-before-completion**.

## Interfaces / boundaries

- `cicd-server` depends only on the GitHub API + a token; it knows nothing about
  Terraform or the agent. Testable in isolation via mocked `httpx`.
- `github_client.py` is the only module that talks HTTP; `server.py` handles MCP
  + audit; `config.py` handles env. Same separation as `infra-server`.
- The agent depends on MCP tool contracts (names + docstrings), not server
  internals.

## Out of scope (this slice)

ArgoCD, Kyverno, the deploy stage, `approve_deploy`, SonarQube, Azure Container
Apps Jobs runner, and provisioning ACR. Each is noted for a later slice.

## Commit decomposition

1. `ci: add ruff lint + coverage to build-test`
2. `feat(cicd): add security scan workflow (gitleaks, semgrep, trivy, sbom)`
3. `feat(cicd): add conditional image build/scan + cosign sign-push`
4. `feat(mcp): add cicd MCP server (trigger/status/scan-report) with audit + tests`
5. `feat(agent): wire agent core to the cicd MCP server`
6. `docs: document phase 2 ci/cd & security`
