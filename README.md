# Gambit — AI-Native Multi-Cloud DevOps Platform

> One AI agent, exposed over MCP, that provisions infrastructure, ships code safely, ships models
> safely, and heals what breaks — with observability and security baked in.

Gambit is an AI-native internal developer platform: you talk to it (chat / CLI / API), and it drives
multi-cloud infrastructure via Terraform, operates a hardened CI/CD + MLOps pipeline, reviews code
with RAG, and self-heals its own deployments. The full vision lives in
[`PROJECT_VISION.md`](PROJECT_VISION.md).

**Core safety principle:** the LLM agent never holds raw cloud credentials or shell access. It only
speaks **MCP tool calls** to purpose-built servers that wrap a narrow, auditable set of operations.

---

## Status — Phase 1 (Foundations)

Implemented in this phase (vision §10):

- **Terraform modules** for Azure networking + AKS + IAM (`infra/`), with a `dev` environment and a
  remote-state backend template.
- **MCP Infra server** (`mcp-servers/infra-server/`) wrapping `terraform plan/apply/destroy/state show`,
  with every tool call written to `audit.log`.
- **Agent Core** (`agent-core/`) — a LangGraph + FastAPI service that chats, calls the MCP server,
  and **requires human confirmation before any `apply`/`destroy`** (a LangGraph `interrupt` node).
- **CI skeleton** (`.github/workflows/ci.yml`) — build + test only (no security scans yet).
- **`docker-compose.yml`** — spins up the Agent Core + Infra MCP server locally for development.

Later phases (CI/CD & security, Code Intelligence, MLOps, Observability & auto-remediation,
multi-cloud, frontend) are scaffolded as placeholders. See [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

---

## Repository layout (see `PROJECT_VISION.md` §8)

```
agent-core/            LangGraph orchestrator + chat API (FastAPI)
mcp-servers/           MCP tool servers (infra-server is live; others are placeholders)
infra/                 Terraform modules + environments + helm
cicd/                  CI/CD assets (runnable workflow is at .github/workflows/)
code-intel-service/    RAG code analysis (Phase 3)
mlops/                 MLOps pipelines (Phase 4)
observability/         Dashboards, alerts, auto-remediation (Phase 4-5)
frontend/              Chat UI (Phase 5)
docs/                  ARCHITECTURE.md, SECURITY.md, DEMO_SCRIPT.md
```

---

## Quickstart (local dev)

```bash
cp .env.example .env          # fill in ANTHROPIC_API_KEY (Azure creds only needed for real applies)
docker compose up --build     # starts infra-server (:8000) and agent-core (:8080)

# health checks
curl localhost:8000/health    # (MCP server exposes /mcp; see agent-core for chat)
curl localhost:8080/health

# chat: ask the agent to plan an environment
curl -s localhost:8080/chat -H 'content-type: application/json' \
  -d '{"thread_id":"demo","message":"Plan a dev AKS cluster."}'

# when the agent wants to apply, /chat returns status "awaiting_confirmation"; confirm with:
curl -s localhost:8080/confirm -H 'content-type: application/json' \
  -d '{"thread_id":"demo","decision":"yes"}'
```

Local chat and `terraform validate` need no cloud account; a real `terraform apply` needs the
`ARM_*` Azure credentials in `.env`.

---

## Documentation

- [`PROJECT_VISION.md`](PROJECT_VISION.md) — full scope, architecture, and roadmap.
- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) — what Phase 1 built and how it fits together.
- [`docs/SECURITY.md`](docs/SECURITY.md) — security model.
- [`docs/DEMO_SCRIPT.md`](docs/DEMO_SCRIPT.md) — demo journeys / acceptance tests.
