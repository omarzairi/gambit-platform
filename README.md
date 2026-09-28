# Gambit

[![CI](https://github.com/omarzairi/gambit-platform/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/omarzairi/gambit-platform/actions/workflows/ci.yml)
[![Security](https://github.com/omarzairi/gambit-platform/actions/workflows/security.yml/badge.svg?branch=main)](https://github.com/omarzairi/gambit-platform/actions/workflows/security.yml)

**An AI DevOps agent that can plan and change cloud infrastructure, but can't touch it without your approval.**

You chat with Gambit. It runs Terraform plans, drives GitHub Actions, reviews code and checks
platform health. The model never gets a shell or cloud credentials: it can only call a small set of
audited [MCP](https://modelcontextprotocol.io) tools, and `terraform apply` and `destroy` pause until
a human says yes.

![Gambit asking for approval before a destructive Terraform action](docs/images/approval.png)

*The chat UI, showing a real `terraform plan` of a demo configuration with placeholder resources.*

## What it does

| Ask | What happens |
|-----|--------------|
| "Plan the dev environment" | Runs `terraform plan` for an Azure VNet, AKS and IAM, and explains the result |
| "Apply it" | Stops, shows you the plan, and runs only if you approve |
| "Is this codebase secure?" | Scans the repo and combines the findings with the latest CI security results |
| "How did the last pipeline run go?" | Reads the run and its jobs from GitHub Actions |
| "Are any alerts firing?" | Queries Prometheus for active and recent alerts |

## How it works

```mermaid
flowchart TD
    U["You: chat UI or HTTP API"] --> A["Agent Core<br/>LangGraph + FastAPI"]
    A -->|apply / destroy| G{"Human gate"}
    G -->|approved| I
    G -->|denied| A
    A -->|plan, state| I["infra-server"] --> TF["Terraform → Azure"]
    A --> C["cicd-server"] --> GH["GitHub Actions"]
    A --> R["code-intel-server"] --> E["Code analysis engine"]
    A --> O["observability-server"] --> P["Prometheus"]
    P -->|scrapes /metrics| A
    P --> GF["Grafana"]
```

Each server wraps one narrow set of operations and writes every call to its own audit log.

| Component | Tools |
|-----------|-------|
| [`infra-server`](mcp-servers/infra-server) | `terraform_plan`, `terraform_state_show`, `terraform_apply` 🔒, `terraform_destroy` 🔒 |
| [`cicd-server`](mcp-servers/cicd-server) | `trigger_pipeline`, `get_pipeline_status`, `get_scan_report` |
| [`code-intel-server`](mcp-servers/code-intel-server) | `analyze_repo`, `analyze_diff`, `get_refactor_suggestion` |
| [`observability-server`](mcp-servers/observability-server) | `query_metrics`, `get_alerts`, `get_alert_history` |

🔒 needs human approval

## Quickstart

You need Docker and an [Anthropic API key](https://console.anthropic.com/).

```bash
git clone https://github.com/omarzairi/gambit-platform.git
cd gambit-platform
cp .env.example .env        # set ANTHROPIC_API_KEY
docker compose up --build
```

| Service | URL |
|---------|-----|
| Chat | <http://localhost:8080> |
| Grafana dashboard | <http://localhost:3000/d/gambit-agent> |
| Prometheus | <http://localhost:9090> |

Code review and health checks work straight away. Two features need credentials in `.env`:

- **Pipelines:** `GITHUB_TOKEN` and `GITHUB_REPO`
- **Terraform plan and apply:** the `ARM_*` Azure variables

A real apply creates billable Azure resources. Ask Gambit to destroy the environment when you're done.

You can also use the API directly:

```bash
curl -s localhost:8080/chat -H 'content-type: application/json' \
  -d '{"thread_id":"demo","message":"Plan and apply the dev environment"}'
# {"status":"awaiting_confirmation", "interrupt":{"actions":[...],"plan":"..."}}

curl -s localhost:8080/confirm -H 'content-type: application/json' \
  -d '{"thread_id":"demo","decision":"yes"}'
```

## Engineering highlights

- **The approval gate is part of the graph, not the prompt.** `apply` and `destroy` can only reach the
  tool executor through a LangGraph interrupt. [Tests](agent-core/tests/test_gate.py) run the compiled
  graph and check that nothing executes before approval, or after a denial.
- **The project reviews its own pull requests.** The code analysis engine runs on every PR, comments
  inline and blocks on high-severity findings. The blocking check is deterministic and works offline;
  the LLM pass only advises.
- **Security checks block merges.** Gitleaks, Semgrep and Trivy (dependencies, Terraform and images)
  run on every push. GitHub Actions are pinned to commit SHAs and containers run as non-root.
- **Alert rules have unit tests.** CI runs `promtool test rules`, including a case that checks one
  failure on an idle system stays quiet.

## Project status

| Area | Status |
|------|--------|
| Agent, approval gate, chat UI | ✅ Working |
| Terraform for Azure (network, AKS, IAM) | ✅ Validated and scanned in CI |
| CI/CD control and security gates | ✅ Working |
| Code review engine (Python, JavaScript, TypeScript) | ✅ Working |
| Metrics, alerts, dashboard | ✅ Working in the local stack |
| Image signing and push to Azure Container Registry | 🟡 In the pipeline, off until registry secrets are set |
| MLOps pipeline, Airflow, auto-remediation | ⬜ Planned |
| ArgoCD and Kyverno deploys, AWS and GCP modules | ⬜ Planned |

**Known limits:** the API has no authentication, so compose publishes it on localhost only. Chat
state is kept in memory and is lost on restart.

## Development

Each component has its own tests, which need no cloud account, API key or network:

```bash
cd agent-core            # or any directory under mcp-servers/, or code-intel-service
pip install -r requirements.txt
pytest
```

`code-intel-server` also needs the engine: `pip install -e ../../code-intel-service`.
Lint everything from the root with `ruff check .`. CI uses Python 3.12.

## Documentation

- [Architecture](docs/ARCHITECTURE.md): components, request flow and design decisions
- [Security model](docs/SECURITY.md): what is enforced, and what isn't yet
- [Demo script](docs/DEMO_SCRIPT.md): a 10-minute walkthrough
- [Project vision](PROJECT_VISION.md): the full long-term plan
