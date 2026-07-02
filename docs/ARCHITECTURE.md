# Architecture — Phase 1 (Foundations)

This document describes what Phase 1 of Gambit actually builds, how the pieces
fit together, and what comes next. For the full product vision see
[`PROJECT_VISION.md`](../PROJECT_VISION.md).

---

## What Phase 1 delivers

The foundational slice of the platform: **you chat with an agent, it plans and
provisions Azure infrastructure via Terraform, and it cannot make a destructive
change without your explicit confirmation.**

| Vision module | Status |
|---------------|----------------|
| A — Agent Core | ✅ LangGraph + FastAPI, HITL gate, pluggable LLM |
| B — Infra Provisioning & Networking | ✅ Terraform modules (network/aks/iam) + Infra MCP server |
| C — CI/CD | 🟢 security-gated CI + CI/CD MCP server (deploy stage deferred) |
| D — Code Intelligence | ⬜ placeholder (Phase 3) |
| E — MLOps | ⬜ placeholder (Phase 4) |
| F — Observability & Auto-Remediation | ⬜ placeholder (Phase 4–5) |

---

## Component diagram

```
        ┌───────────────────────────┐
        │   User / Developer        │
        │   (HTTP: /chat, /confirm) │
        └─────────────┬─────────────┘
                      │  JSON over HTTP
                      ▼
        ┌───────────────────────────────────────────┐
        │           AGENT CORE  (:8080)              │
        │  FastAPI  +  LangGraph state machine       │
        │                                            │
        │   agent ──route──┬─ read tools ─► tools ──┐│
        │      ▲           │                        ││
        │      │           └─ apply/destroy ─►      ││
        │      │                 human_gate         ││
        │      │              (interrupt: needs     ││
        │      │               human "yes")         ││
        │      └──────────────◄─────────────────────┘│
        │  LLM: init_chat_model (anthropic /          │
        │       claude-sonnet-4-6, pluggable)         │
        └─────────────────────┬──────────────────────┘
                              │  MCP tool calls (streamable-HTTP, /mcp)
                              ▼
        ┌───────────────────────────────────────────┐
        │      INFRA MCP SERVER  (:8000)  FastMCP    │
        │  terraform_plan / apply / destroy /        │
        │  state_show   →   audit.log (JSON lines)   │
        └─────────────────────┬──────────────────────┘
                              │  subprocess: terraform CLI
                              ▼
        ┌───────────────────────────────────────────┐
        │  Terraform: infra/environments/dev         │
        │  modules: network → aks → iam              │
        │  provider azurerm (creds from ARM_* env)   │
        └─────────────────────┬──────────────────────┘
                              ▼
                     Azure (RG, VNet/subnet/NSG,
                     AKS, user-assigned identity)
```

**Core safety principle (vision §4):** the LLM never has cloud credentials or a
shell. It can only emit MCP tool calls to the Infra server, which wraps a narrow,
audited set of Terraform operations.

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

State is persisted per `thread_id` by the graph's checkpointer (in-memory in
Phase 1 — one process; swap in a durable checkpointer for multi-worker/prod).

**Guarantee:** `terraform_apply` / `terraform_destroy` can reach the executor
*only* through `human_gate`. This is enforced by `route_after_agent` and covered
by unit tests (`agent-core/tests/test_routing.py`).

---

## MCP tool surface (Infra server)

| Tool | Terraform | Safe? |
|------|-----------|-------|
| `terraform_plan(environment="dev")` | `plan` | read-only |
| `terraform_apply(environment="dev")` | `apply -auto-approve` | destructive → gated |
| `terraform_destroy(environment="dev")` | `destroy -auto-approve` | destructive → gated |
| `terraform_state_show(environment="dev", address="")` | `state show` / `state list` | read-only |

`apply`/`destroy` use `-auto-approve` because the confirmation gate lives in the
Agent Core. An MCP-side approval token (defense-in-depth, vision §5.2) is a
Phase 2 hardening.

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
- Phase 2 moves secrets into **Azure Key Vault**.

---

## Repository layout (this phase)

| Path | Role |
|------|------|
| `agent-core/` | LangGraph graph (`graph/`), MCP client (`mcp_client/`), FastAPI (`api/`) |
| `mcp-servers/infra-server/` | FastMCP server wrapping Terraform + audit log |
| `infra/modules/{network,aks,iam}/` | Reusable Azure Terraform modules |
| `infra/environments/dev/` | Composes the modules; provider + backend template |
| `.github/workflows/ci.yml` | build + test CI (authoritative workflow location) |
| `docker-compose.yml` | local dev stack (agent-core + infra-server) |

Everything else in the tree is a placeholder for later phases.

---

## Running it

See the [root README](../README.md) quickstart. In short: `cp .env.example .env`,
set `ANTHROPIC_API_KEY`, `docker compose up --build`, then POST to `/chat` and
`/confirm` on `:8080`.

---

## Phase 2 — CI/CD & Security (slice A + B)

**Security-gated CI.** `security.yml` runs on every push/PR and blocks on high
severity: Gitleaks (secrets), Semgrep (`--config auto --error`), Trivy `fs`
(deps) + `config` (IaC over `infra/`) + `image` (built service images). Syft
SBOMs are uploaded as artifacts; Cosign signing + ACR push run only when
`ACR_*` repo secrets exist (green without a cloud account). `ci.yml` adds ruff
lint + coverage.

**CI/CD MCP server** (`mcp-servers/cicd-server/`, :8001) wraps the GitHub Actions
REST API: `trigger_pipeline`, `get_pipeline_status`, `get_scan_report`. These are
non-destructive, so the agent calls them without the human gate. The Agent Core
now connects to both `infra` and `cicd` MCP servers through one client.

Deferred to a later slice: ArgoCD GitOps + Kyverno (needs live AKS), SonarQube,
`approve_deploy`, and provisioning ACR.

---

## What comes next

- **Phase 3 — Code Intelligence:** RAG ingestion + analysis service, wired into
  CI as a PR-review stage; MCP "Code Intel" server.
- **Phase 4 — MLOps + Observability:** Airflow + Prometheus/Grafana on AKS, an
  ML pipeline, model monitoring; MCP "MLOps" + "Observability" servers.
- **Phase 5 — Auto-remediation, multi-cloud, frontend, polish.**

### Open decisions — recommendations to confirm before Phase 2 (vision §12)

1. **LLM provider — decided:** Anthropic `claude-sonnet-4-6`, pluggable via
   `init_chat_model` (`LLM_PROVIDER`/`LLM_MODEL`).
2. **MLOps engine (Phase 4) — recommend Azure ML Pipelines** over Kubeflow:
   managed, far lower ops burden for a solo engineer, faster to demo. Document
   "Kubeflow-on-AKS" as the portable extension pattern.
3. **RAG vector store (Phase 3) — recommend pgvector** (Azure Database for
   PostgreSQL): one datastore, lowest cost, no extra service, first-class
   LangChain support. (Chroma = local dev only; Weaviate = another service.)
4. **Frontend (Phase 5) — recommend a lightweight React+Vite chat widget** that
   calls `/chat` and `/confirm`; defer a full app to protect backend depth.
5. **Multi-cloud "realness" (vision §12.3) — recommend one working AWS/GCP
   resource + a documented extension pattern**, rather than fully built-out
   parallel stacks.
