# MCP Server — Infra Provisioning

Wraps the Terraform CLI as a narrow, audited set of MCP tools. The LLM agent
never runs shell commands or holds cloud credentials directly — it can only call
these four tools over MCP:

| Tool | What it does | Safe? |
|------|--------------|-------|
| `terraform_plan(environment="dev")` | `terraform plan` — shows what would change | read-only |
| `terraform_apply(environment="dev")` | `terraform apply -auto-approve` — creates/updates resources | **destructive** |
| `terraform_destroy(environment="dev")` | `terraform destroy -auto-approve` — tears down resources | **destructive** |
| `terraform_state_show(environment="dev", address="")` | `state show <addr>`, or `state list` when `address` is empty | read-only |

Every invocation is appended to `audit.log` as one JSON line
(`timestamp`, `tool`, `params`, `status`, `returncode`).

## Safety model

`apply`/`destroy` run with `-auto-approve` **because the human-in-the-loop
confirmation gate lives in the Agent Core** (a LangGraph `interrupt` node), which
presents the plan and requires an explicit "yes" before ever calling these tools.
An MCP-side approval token is planned for Phase 2 as defense-in-depth
(vision §5.2 / §9).

## Configuration (env vars)

| Var | Default | Purpose |
|-----|---------|---------|
| `INFRA_DIR` | `<repo>/infra` (`/infra` in Docker) | Where terraform environments live. |
| `AUDIT_LOG_PATH` | `<repo>/audit.log` (`/data/audit.log` in Docker) | Audit log location. |
| `MCP_INFRA_HOST` | `0.0.0.0` | Bind host. |
| `MCP_INFRA_PORT` | `8000` | Bind port (serves MCP at `/mcp`). |
| `ARM_*`, `TF_VAR_*` | — | Forwarded to terraform (Azure creds, region, etc.). |

## Run

```bash
# Local (needs terraform on PATH)
pip install -r requirements.txt
python server.py           # serves streamable-HTTP MCP at http://localhost:8000/mcp

# Docker (terraform baked into the image)
docker build -t gambit-infra-server .
```

Usually you run it via the root `docker-compose.yml` alongside the Agent Core.

## Test

```bash
pip install -r requirements.txt
pytest        # subprocess + filesystem are mocked; no terraform/cloud needed
```
