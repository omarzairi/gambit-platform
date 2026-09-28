# Architecture

How Gambit is put together today. For the long-term plan see
[`PROJECT_VISION.md`](../PROJECT_VISION.md); for limits and known gaps see
[`SECURITY.md`](SECURITY.md).

| Module | Status |
|--------|--------|
| A: Agent Core | ✅ LangGraph + FastAPI, approval gate, pluggable LLM, chat UI |
| B: Infrastructure | ✅ Terraform modules (network, AKS, IAM) + infra MCP server |
| C: CI/CD | ✅ security-gated CI + CI/CD MCP server; GitOps deploy not built |
| D: Code Intelligence | ✅ analysis engine, linters, PR gate + code-intel MCP server |
| E: MLOps | ⬜ not built |
| F: Observability | 🟡 metrics, alerts, dashboard + MCP server; auto-remediation not built |

## Components

```mermaid
flowchart LR
    UI["Chat UI / HTTP"] --> A["agent-core :8080"]
    A -->|MCP| I["infra-server :8000"] --> TF["terraform CLI → Azure"]
    A -->|MCP| C["cicd-server :8001"] --> GH["GitHub REST API"]
    A -->|MCP| R["code-intel-server :8002"] --> E["code_intel engine"]
    A -->|MCP| O["observability-server :8003"] --> P["Prometheus :9090"]
    P -->|scrape| A
    G["Grafana :3000"] --> P
```

The agent connects to all four servers over streamable HTTP and builds its graph on the first
request. If any server is unreachable, that request returns 503 and the next one retries.

**Core safety principle:** the model has no credentials and no shell. It can only emit MCP tool
calls, and each server wraps a narrow, audited set of operations.

---

## Request & human-in-the-loop flow

A single logical turn can span two HTTP calls because a destructive action pauses
the graph:

1. `POST /chat {thread_id, message}` — e.g. *"create a dev AKS cluster"*.
2. The `agent` node (LLM) decides to call `terraform_plan`; the router sends it
   to the `tools` node, which calls the MCP server; the plan comes back.
3. The `agent` node now wants `terraform_apply`. The router detects a
   **destructive** tool call and sends it to `human_gate`.
4. `human_gate` calls LangGraph's `interrupt()` — the graph **pauses** and
   `/chat` returns `{"status":"awaiting_confirmation","interrupt":{plan, actions}}`.
5. `POST /confirm {thread_id, decision:"yes"}` resumes the graph with
   `Command(resume="yes")`. Approved → `tools` executes the apply. Denied →
   every pending tool call is answered "declined, not executed" and control
   returns to the agent.

State is persisted per `thread_id` by the graph's checkpointer (in-memory,
one process; swap in a durable checkpointer for multi-worker/prod).

**Guarantee:** `terraform_apply` / `terraform_destroy` can reach the executor
*only* through `human_gate`. This is enforced by `route_after_agent` and covered
by tests (`agent-core/tests/test_routing.py` and `test_gate.py`).

---

## MCP tool surface (Infra server)

| Tool | Terraform | Safe? |
|------|-----------|-------|
| `terraform_plan(environment="dev")` | `plan` | read-only |
| `terraform_apply(environment="dev")` | `apply -auto-approve` | destructive → gated |
| `terraform_destroy(environment="dev")` | `destroy -auto-approve` | destructive → gated |
| `terraform_state_show(environment="dev", address="")` | `state show` / `state list` | read-only |

`apply`/`destroy` use `-auto-approve` because the confirmation gate lives in the
Agent Core. A server-side approval token is not implemented yet.

### Audit log

Every tool invocation appends one JSON line to `audit.log`:

```json
{"timestamp":"2026-07-02T18:03:11.412Z","tool":"terraform_apply","params":{"environment":"dev"},"status":"ok","returncode":0}
```

This is the "responsible AI agent" evidence trail (vision §9): who/what/when/params/result.

---

## Secrets & configuration model

- All sensitive values live in a **gitignored `.env`** (copied from `.env.example`),
  loaded via `python-dotenv`. Nothing sensitive is committed.
- Azure credentials (`ARM_SUBSCRIPTION_ID`, `ARM_TENANT_ID`, `ARM_CLIENT_ID`,
  `ARM_CLIENT_SECRET`) are read from the environment by the `azurerm` provider —
  never hardcoded in `.tf` or state.
- Region and other inputs flow via `TF_VAR_*`.
- Remote state uses an **Azure Blob Storage backend** (locking via blob lease);
  the user fills in `infra/environments/dev/backend.tf.tmpl` → `backend.tf`
  (gitignored — it names an account).
- Moving secrets into Azure Key Vault is planned, not built.

---

## Repository layout

| Path | Role |
|------|------|
| `agent-core/` | LangGraph graph, MCP client, FastAPI app, chat UI, metrics |
| `mcp-servers/` | the four MCP servers |
| `code-intel-service/` | the `code_intel` analysis engine and its CLI |
| `infra/` | Terraform modules and the `dev` environment |
| `observability/` | Prometheus config, alert rules, Grafana dashboard |
| `cicd/security/` | scanner configuration and accepted findings |
| `.github/workflows/` | CI, security scans, PR code review |

Directories whose README says "Placeholder" mark planned work.

---

## CI/CD and security

**Security-gated CI.** `security.yml` runs on every push/PR and blocks on high
severity: Gitleaks (secrets), Semgrep (`--config auto --error`), Trivy `fs`
(deps) + `config` (IaC over `infra/`) + `image` (built service images). Syft
SBOMs are uploaded as artifacts; Cosign signing + ACR push run only when
`ACR_*` repo secrets exist (green without a cloud account). `ci.yml` adds ruff
lint + coverage.

**CI/CD MCP server** (`mcp-servers/cicd-server/`, :8001) wraps the GitHub Actions
REST API: `trigger_pipeline`, `get_pipeline_status`, `get_scan_report`. These are
non-destructive, so the agent calls them without the human gate. 

Not built: ArgoCD GitOps + Kyverno (needs live AKS), SonarQube,
`approve_deploy`, and provisioning ACR.

---

## Code intelligence

`code_intel` splits a repo or diff into chunks, retrieves the relevant ones, analyzes them and returns
findings with a file, line, severity and optional patch. The default analyzer is a deterministic,
offline pattern scanner plus Pylint and ESLint. `CODE_INTEL_ANALYZER=llm` adds a model pass.

The same engine gates pull requests (`code-review.yml`). High and critical findings block the merge.
The model pass there is advisory, so a merge never depends on model output.

## Observability

The Agent Core exports turn outcomes, turn duration, requested tool calls and gate decisions at
`/metrics`. Prometheus evaluates the rules in `observability/alerts/`, which have unit tests. Grafana
shows the dashboard, and the agent reads the same data through `observability-server`.

## Design decisions

| Decision | Reason |
|----------|--------|
| Gate in the graph, not the prompt | A prompt can be talked around; a missing edge cannot |
| One MCP server per domain | Each has only the operations it needs, and its own audit log |
| Deterministic PR gate | The same diff always gets the same verdict |
| In-memory vector store with hashing embeddings | Runs offline with no extra service; pgvector is the planned upgrade |
| Static chat UI without a build step | Three files, no frontend toolchain to maintain |
