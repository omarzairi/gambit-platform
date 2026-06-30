# AI-Native Multi-Cloud DevOps, MLOps & Code Intelligence Platform

> **Status:** Vision & Architecture Document (v1.0)
> **Purpose:** This document is the single source of truth for an AI coding agent (or a human collaborator) to understand the full scope, architecture, and intent of this project. It merges four separate Sofrecom PFE subjects into one unified, portfolio-grade platform.
> **Author context:** Built by a single engineer (ex-KuBuddy author — has prior experience with MCP, Kubernetes, Python/FastAPI, Prometheus/Grafana, ArgoCD, LangGraph) over a ~6-month timeframe, with the explicit goal of producing a flagship portfolio project for DevOps / Platform Engineering / AI Engineering roles.

---

## 1. Elevator Pitch

**This platform is an AI agent that runs your platform for you.**

You talk to it (chat / CLI / API). It provisions and manages multi-cloud infrastructure (Azure, AWS, GCP) via Terraform, deploys and secures your CI/CD pipeline, ships and monitors ML models through an MLOps pipeline, watches over your Airflow data pipelines and self-heals them, and can read, analyze, and refactor your codebase using a RAG-powered code intelligence engine — all from one control plane, all observable through one set of dashboards, and all governed by one security/policy layer.

Instead of four disconnected student projects (an infra-provisioning agent, a RAG code analyzer, a multi-cloud CI/CD platform, and an Airflow monitoring tool), this platform treats them as **five cooperating subsystems of one AI-native internal developer platform (IDP)** — which is exactly the kind of product real platform teams (and Orange/Sofrecom-scale orgs) are building in 2025–2026.

---

## 2. Why Merge These Four Subjects

| Original Sofrecom Subject | Role in this platform |
|---|---|
| **Sujet 8** — AI-MultiCloud Interface for Automated Infra Provisioning (LLM · MCP · Terraform · AWS/GCP/Azure) | Becomes the **Agent Core** — the conversational/MCP-driven brain that drives everything else |
| **Sujet 8 (PFE Book variant)** — CI/CD + MLOps sécurisé sur GCP (GitLab CI, Cloud Build, Vertex AI, Secret Manager, Trivy, SonarQube) | Becomes the **CI/CD & MLOps Module** — the pipelines the agent provisions and operates |
| **Sujet 11** — RAG for Automated Code Analysis & Anomaly Detection / Refactoring | Becomes the **Code Intelligence Module** — a RAG+LangGraph service the agent calls to review, explain, and fix code as part of CI/CD |
| **Sujet 44** — Modern Multi-Cloud Infra + CI/CD + AI Agent (GKE, Terraform, GitLab CI, IAM/VPC) | Becomes the **Infrastructure & Networking layer** — the actual Azure/multi-cloud footprint the agent stands up |
| **Sujet 47** — DevOps Platform for Airflow Monitoring + Auto-Remediation (Prometheus, Grafana, Trivy, Kyverno, Falco, ArgoCD) | Becomes the **Observability & Auto-Remediation Module** — proves the agent doesn't just deploy things, it keeps them alive |

**The unifying thesis:** *"One AI agent, exposed over MCP, that provisions infrastructure, ships code safely, ships models safely, and heals what breaks — with full observability and security baked in."*

This single narrative is far more compelling on a CV/interview than four separate mini-projects, because it demonstrates **systems thinking**, not just tool familiarity.

---

## 3. Target Roles This Project Positions For

- AI-Native DevOps / Platform Engineer
- Site Reliability Engineer (SRE) with AI tooling exposure
- MLOps Engineer
- AI Engineer (agentic systems, RAG, LLM tool-use)
- DevSecOps Engineer

---

## 4. High-Level Architecture

```
                              ┌─────────────────────────────┐
                              │        User / Developer      │
                              │  (chat UI, CLI, Slack, API)  │
                              └───────────────┬──────────────┘
                                              │ natural language / commands
                                              ▼
                              ┌─────────────────────────────┐
                              │        AGENT CORE (LLM)      │
                              │  Orchestrator + Planner       │
                              │  (LangGraph state machine)    │
                              └───────────────┬──────────────┘
                                              │ MCP protocol (tool calls)
                 ┌────────────────┬───────────┼───────────────┬─────────────────┐
                 ▼                ▼           ▼               ▼                 ▼
        ┌────────────────┐┌──────────────┐┌───────────┐┌───────────────┐┌────────────────┐
        │ MCP Server:     ││ MCP Server:  ││MCP Server:││ MCP Server:    ││ MCP Server:     │
        │ Infra           ││ CI/CD        ││Code Intel ││ MLOps          ││ Observability & │
        │ Provisioning    ││ Control      ││(RAG)      ││ Control        ││ Remediation     │
        │                 ││              ││           ││                ││                 │
        │ Terraform exec  ││ GitHub       ││LangGraph  ││ Azure ML /     ││ Prometheus,     │
        │ plan/apply/     ││ Actions      ││agent +    ││ Kubeflow       ││ Grafana, Falco, │
        │ destroy, state  ││ trigger,     ││vector DB  ││ pipelines,     ││ Kyverno, alert  │
        │ inspection      ││ scan gating  ││over repo  ││ model registry ││ + auto-heal     │
        └───────┬─────────┘└──────┬───────┘└─────┬─────┘└───────┬────────┘└────────┬────────┘
                │                 │              │              │                  │
                ▼                 ▼              ▼              ▼                  ▼
        ┌─────────────────────────────────────────────────────────────────────────────────┐
        │             MULTI-CLOUD INFRASTRUCTURE (Azure primary, AWS/GCP optional)          │
        │  AKS / Container Apps · VNet · IAM/RBAC · Azure SQL · Azure DNS · Azure Firewall │
        │  Key Vault · Airflow (on K8s) · GitHub Actions Runners · Azure ML · ACR           │
        └─────────────────────────────────────────────────────────────────────────────────┘
```

**Core design principle:** the LLM agent never has raw cloud credentials or shell access. It only speaks **MCP tool calls** to purpose-built MCP servers, each of which wraps a narrow, auditable set of operations (Terraform, GitHub API, Airflow API, kubectl via RBAC-scoped service accounts, etc.). This is the same safety pattern used by production agentic systems and is a strong talking point in interviews ("I designed for least-privilege tool access, not agent autonomy over raw infra").

---

## 5. The Five Modules (Detailed)

### 5.1 Module A — Agent Core (the "brain")
**Origin:** Sujet 8 (AI-MultiCloud Interface)

- LLM-based orchestrator (Claude or GPT via API) using **LangGraph** as the state machine / planner.
- Exposed via chat interface (web UI) + CLI + optionally Slack bot.
- Talks to all other modules exclusively through **MCP (Model Context Protocol)** tool servers — never direct cloud SDK calls from the agent itself.
- Responsibilities:
  - Interpret natural-language requests ("provision a staging AKS cluster with a Postgres instance and lock down ingress to our office IP")
  - Decompose into a plan (Terraform module selection → variables → plan → confirm → apply)
  - Require human confirmation before any `apply`/`destroy` (safety gate)
  - Maintain conversation + infra state memory (what exists, what changed, drift detection)
  - Route requests to the right downstream module (infra vs CI/CD vs MLOps vs code review vs remediation)
- **Stretch goal:** self-critique loop — after an action, agent checks the actual cloud state matches intent (drift detection) and reports discrepancies.

### 5.2 Module B — Infrastructure Provisioning & Networking
**Origin:** Sujet 8 (PFE Book) + Sujet 44

- **Terraform** as the sole IaC engine, organized into reusable modules:
  - `modules/network` (VNet, subnets, Azure DNS, Azure Firewall / NSG rules)
  - `modules/aks` (AKS cluster + node pools, Workload Identity / managed identity)
  - `modules/iam` (least-privilege service principals and managed identities per module)
  - `modules/data` (Azure SQL, storage accounts, Key Vault)
  - `modules/aws` and `modules/gcp` (optional, for the "multi-cloud" story — even a minimal S3/VM provisioning target is enough to prove multi-cloud capability)
- Remote state (Azure Blob Storage backend) with locking.
- The MCP "Infra" server exposes tools like `terraform_plan`, `terraform_apply`, `terraform_state_show`, `terraform_destroy` — each scoped, logged, and requiring an approval token from the agent conversation.
- **Security:** all secrets in Azure Key Vault, never in state files or env vars in plaintext.

### 5.3 Module C — CI/CD Pipeline (secure & industrialized)
**Origin:** Sujet 8 (PFE Book)

- **GitHub Actions** (primary) with **Azure Container Apps Jobs** as a secondary/alternative runner target — demonstrates portability.
- Pipeline stages:
  1. **Build** — containerize services (Docker), push to Azure Container Registry (ACR)
  2. **Test** — unit + integration tests
  3. **Security scan gate** — this is where Module D (Code Intelligence) and classic scanners cooperate:
     - **SonarQube** — static analysis / code smells / coverage
     - **Trivy** — container & IaC vulnerability scanning
     - **Gitleaks** — secret scanning
     - **Semgrep** — SAST rules
     - **Syft** — SBOM generation
     - **Cosign** — image signing
     - Pipeline fails the build if critical vulnerabilities/secrets are found (policy-as-code gate)
  4. **Deploy** — GitOps-style deploy via **ArgoCD** to AKS, gated by **Kyverno** admission policies
  5. **Notify** — results posted back to the agent chat ("build #245 passed, 2 medium CVEs waived, deployed to staging")
- The MCP "CI/CD" server exposes tools like `trigger_pipeline`, `get_pipeline_status`, `get_scan_report`, `approve_deploy`.

### 5.4 Module D — Code Intelligence (RAG-based analysis, anomaly detection, refactoring)
**Origin:** Sujet 11

- A dedicated service (Python/FastAPI + LangGraph) that:
  - Ingests the target repo (or a diff/PR) into a **vector store** (chunked by function/class, embedded)
  - Runs a **RAG pipeline**: retrieve relevant code context → LLM reasons about bugs, code smells, anti-patterns, security issues, and refactor suggestions
  - Supports multi-language analysis (Python, TypeScript/JS at minimum) by wrapping existing static analyzers (Pylint, ESLint) and feeding their output into the RAG context — this satisfies the "generic multilangage framework" requirement without reinventing static analysis
  - Produces structured output: `{ file, line, severity, category, explanation, suggested_fix (diff) }`
  - Optionally exposes a **VS Code extension** (using the VS Code Extension API mentioned in the original subject) for inline suggestions — good stretch goal, not MVP-critical
- **Where it plugs into the bigger system:** invoked automatically as a CI/CD pipeline stage (PR-triggered code review bot) AND callable directly by the Agent Core ("review the last commit on branch X and summarize risk").
- The MCP "Code Intel" server exposes tools like `analyze_repo`, `analyze_diff`, `get_refactor_suggestion`.

### 5.5 Module E — MLOps Pipeline
**Origin:** Sujet 8 (PFE Book)

- **Azure ML Pipelines** (or Kubeflow Pipelines on AKS if you want to stay more cloud-agnostic) for:
  - Data validation → training → evaluation → model registry → conditional deployment
  - The "model" being trained can be small and pragmatic — e.g., a model that supports the RAG/anomaly-detection module (embedding fine-tune, or a classifier that scores code-risk), so MLOps and Code Intelligence reinforce each other narratively.
- Model monitoring (drift, latency, prediction distribution) surfaced in the same Grafana dashboards as infra metrics — "one pane of glass."
- The MCP "MLOps" server exposes tools like `trigger_training_pipeline`, `get_model_metrics`, `promote_model`.

### 5.6 Module F — Observability & Auto-Remediation
**Origin:** Sujet 47

- **Airflow** deployed on AKS (containerized, via the Terraform/Helm modules from Module B) orchestrates the MLOps and CI/CD adjacent batch jobs (e.g., nightly re-embedding of the codebase for RAG, scheduled model retraining).
- **Monitoring stack:**
  - Prometheus + Grafana for infra, Airflow DAG/task, and model metrics
  - Falco for runtime security anomaly detection (K8s syscall-level)
  - Kyverno for policy enforcement (admission control — e.g., "no privileged containers", "images must be signed by Cosign")
- **Alerting:** Alertmanager → Slack/agent chat, including predictive alerts (e.g., "this DAG's runtime has grown 40% over 2 weeks, likely to breach SLA soon" — simple trend-based heuristic is enough, doesn't need to be fancy ML).
- **Auto-remediation:** a small controller (Python, watches K8s events / Airflow API) that can:
  - Restart failed pods/tasks automatically (with backoff + max-retry policy)
  - Roll back a bad ArgoCD deploy automatically if error rate spikes post-deploy
  - Escalate to the Agent Core chat if auto-remediation fails twice ("I tried restarting task X twice, still failing, here's the log excerpt — want me to roll back?")
- The MCP "Observability" server exposes tools like `get_dag_status`, `restart_task`, `get_alert_history`, `trigger_rollback`.

---

## 6. End-to-End User Journeys (use these as demo scripts / acceptance tests)

1. **"Provision me a staging environment"**
   User → Agent Core → plans Terraform (network+AKS+DB) → shows plan → user confirms → Module B applies → Module F starts scraping metrics automatically → agent reports back with dashboard link.

2. **"Ship this PR"**
   Developer opens PR → GitHub Actions triggers → Module D reviews the diff (RAG) and comments inline suggestions → security scans run (Module C) → if clean, ArgoCD deploys to staging → Module F dashboards update → agent posts a chat summary.

3. **"A model just went live, keep an eye on it"**
   Module E promotes a model → Module F starts tracking prediction drift/latency → if anomaly, alert fires → auto-remediation attempts restart/rollback → agent escalates to user if unresolved.

4. **"Why is this DAG slow?"**
   User asks Agent Core → agent queries Module F for DAG task history → returns trend analysis + suggests remediation (e.g., scale node pool via Module B).

5. **"Is this codebase secure?"**
   User asks Agent Core → routes to Module D for a full-repo RAG scan + Module C's latest scan reports (Trivy/Semgrep/Gitleaks) → agent synthesizes a single risk report.

These five journeys are your **demo reel** for interviews and your **integration test suite** for the project itself.

---

## 7. Technology Stack (consolidated)

| Layer | Technology |
|---|---|
| Agent / Orchestration | Python, LangGraph, MCP (Model Context Protocol), FastAPI |
| LLM | Claude or GPT-family via API (pluggable) |
| IaC | Terraform (Azure primary; AWS/GCP modules optional) |
| Cloud | Azure (AKS, Container Apps, VNet, IAM/RBAC, Azure SQL, Azure DNS, Azure Firewall, Key Vault, ACR) |
| CI/CD | GitHub Actions, Azure Container Apps Jobs (secondary), ArgoCD (GitOps deploy) |
| Security / DevSecOps | Trivy, SonarQube, Semgrep, Gitleaks, Syft (SBOM), Cosign, Kyverno, Falco |
| MLOps | Azure ML Pipelines (or Kubeflow), model registry, Azure ML Model Monitoring |
| Data Orchestration | Apache Airflow on Kubernetes (Docker), Helm |
| Code Intelligence | Python, TypeScript/JS static analyzers (Pylint, ESLint), vector DB (e.g. pgvector/Chroma/Weaviate), Hugging Face / PyTorch for embeddings |
| Observability | Prometheus, Grafana, Alertmanager |
| Frontend | React.js (chat UI + dashboards, or Grafana embeds) |
| Auth/Secrets | Azure Key Vault, Workload Identity / Managed Identity |

> **Note on scope flexibility:** the user (project owner) has explicitly said technologies and architecture can flex to fit a single cohesive project — this table is a strong default, not a hard requirement. The AI agent helping build this should feel free to propose swaps (e.g., Kubeflow instead of Azure ML for portability, or a single-cloud-first approach with AWS/GCP as a documented "extension pattern" rather than fully built out) if it reduces complexity without weakening the portfolio story.

---

## 8. Repository Structure (proposed monorepo layout)

```
project/
├── agent-core/                # LangGraph orchestrator, chat UI backend
│   ├── graph/                 # LangGraph nodes/edges definitions
│   ├── mcp_client/
│   └── api/                   # FastAPI app exposing agent to frontend
├── mcp-servers/
│   ├── infra-server/          # wraps Terraform ops
│   ├── cicd-server/           # wraps GitHub Actions / Azure ops
│   ├── code-intel-server/     # wraps RAG code analysis
│   ├── mlops-server/          # wraps Azure ML / Kubeflow ops
│   └── observability-server/  # wraps Prometheus/Airflow/remediation ops
├── infra/
│   ├── modules/                # terraform modules (network, aks, iam, data, aws, gcp)
│   ├── environments/           # dev / staging / prod tfvars
│   └── helm/                   # airflow, argocd, monitoring stack charts
├── cicd/
│   ├── .github/workflows/      # GitHub Actions workflow files
│   ├── azure-container-jobs/   # Azure Container Apps Jobs runner config
│   └── policies/               # kyverno policies, OPA/gatekeeper if used
├── code-intel-service/
│   ├── ingestion/               # repo chunking + embedding pipeline
│   ├── rag/                     # retrieval + LLM reasoning graph
│   └── vscode-extension/        # optional stretch goal
├── mlops/
│   ├── pipelines/               # Azure ML / Kubeflow pipeline defs
│   └── models/
├── observability/
│   ├── dashboards/              # grafana JSON
│   ├── alerts/                  # prometheus/alertmanager rules
│   └── remediation-controller/  # python auto-heal service
├── frontend/                    # React chat UI + dashboard shell
├── docs/
│   ├── ARCHITECTURE.md
│   ├── SECURITY.md
│   └── DEMO_SCRIPT.md
└── PROJECT_VISION.md            # this file
```

---

## 9. Non-Functional Requirements

- **Security-first:** least-privilege IAM/RBAC everywhere, no standing agent credentials to raw cloud APIs, all destructive actions require human-in-the-loop confirmation, all secrets in Azure Key Vault, all images signed (Cosign) and scanned (Trivy) before deploy.
- **Auditability:** every MCP tool call logged (who/what/when/params/result) — this alone is a great "responsible AI agent design" talking point.
- **Cost-consciousness:** since this is a personal/portfolio project, default environments should be minimal-cost (e.g., AKS with small node pools or spot instances, auto-shutdown of dev/staging outside demo windows, free-tier services where possible). Document a `terraform destroy` runbook to avoid surprise billing.
- **Reproducibility:** everything as code — infra, pipelines, policies, dashboards (Grafana-as-code / JSON committed to repo).
- **Demonstrability:** the project must be demoable end-to-end in ~10–15 minutes for interviews (see Section 6 journeys) — this constrains scope more than any single technical requirement.

---

## 10. Phased Roadmap (6 months, single engineer)

Given this merges what were originally 4 separate multi-intern subjects, **scope discipline is critical**. Recommended phasing:

**Phase 1 (Weeks 1–4) — Foundations**
- Terraform modules for network + AKS (Azure only first)
- Basic MCP "Infra" server + minimal Agent Core that can plan/apply via chat
- Repo scaffolding, CI skeleton (build+test only, no scans yet) via GitHub Actions

**Phase 2 (Weeks 5–9) — CI/CD & Security**
- Full GitHub Actions pipeline with Trivy/SonarQube/Gitleaks/Semgrep gates
- ArgoCD GitOps deploy + Kyverno policies
- MCP "CI/CD" server, agent can trigger/report on pipelines

**Phase 3 (Weeks 10–15) — Code Intelligence**
- RAG ingestion pipeline + vector store
- Code analysis / anomaly detection service
- Wire into CI/CD as an automated PR-review stage
- MCP "Code Intel" server

**Phase 4 (Weeks 16–20) — MLOps + Observability**
- Airflow on AKS, Prometheus/Grafana stack
- Azure ML (or Kubeflow) pipeline for a small model tied to the code-intel service
- Model monitoring dashboards
- MCP "MLOps" + "Observability" servers

**Phase 5 (Weeks 21–24) — Auto-Remediation, Multi-Cloud Extension, Polish**
- Auto-remediation controller + Falco runtime alerts
- Optional: minimal AWS/GCP Terraform module to prove multi-cloud claim
- Frontend chat UI polish, dashboard embeds
- Documentation, demo script, architecture diagrams for portfolio/README
- Load-test the 5 user journeys from Section 6 end-to-end

**Cut lines if time runs short (in order of what to drop first):** GCP/AWS modules → VS Code extension → predictive alerting → Azure Container Apps Jobs secondary target → Kyverno/Falco (keep Trivy as minimum security bar).

---

## 11. Success Metrics (for the portfolio narrative)

- Can provision a full staging environment from a single chat message, end-to-end, in under 10 minutes.
- A PR with an intentionally introduced bug/vulnerability is caught automatically by Module D or Module C's scanners before merge.
- A simulated pod/task failure is auto-remediated without human intervention, visible in Grafana + agent chat log.
- One clean architecture diagram + one clean README + one 10-minute demo video/script exist and are polished — these matter as much as the code for portfolio impact.

---

## 12. Open Decisions for the Building Agent to Flag/Propose

When an AI coding agent starts implementing this, it should proactively raise and help decide:
1. Which LLM provider/API to standardize on for Agent Core and Code Intelligence (cost vs capability tradeoff).
2. Kubeflow vs Azure ML Pipelines for MLOps (portability vs Azure-native polish).
3. How "real" the multi-cloud story needs to be — fully built AWS/GCP modules vs a documented extension pattern with one working example resource.
4. Vector DB choice for RAG (self-hosted pgvector/Chroma vs managed) based on cost constraints.
5. Whether the chat frontend is a from-scratch React app or a lighter-weight embed (e.g., a simple chat widget) given time budget.

---

## 13. One-Sentence Summary (for README/CV)

*"This platform is an AI agent, built on MCP and LangGraph, that provisions and secures multi-cloud infrastructure, operates a hardened CI/CD and MLOps pipeline, reviews code via RAG-based analysis, and autonomously monitors and self-heals its own deployments — a single AI-native internal developer platform spanning Cloud, DevSecOps, MLOps, and Agentic AI."*
