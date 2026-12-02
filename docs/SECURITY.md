# Security model

The agent is treated as untrusted. A model can be wrong, or be steered by text it reads in code, logs
or tool output, so the limits below sit outside the prompt.

![Approval flow](images/approval-flow.png)

## What is enforced

| Control | Where |
|---------|-------|
| The model has no shell and no credentials; it can only emit MCP tool calls | `mcp-servers/` |
| `terraform_apply` and `terraform_destroy` need human approval, shown with the latest plan | `agent-core/graph/build.py`, tested in `tests/test_gate.py` |
| Only an explicit yes approves; anything else denies | `is_approval` |
| Every tool call is appended to the server's `audit.log` | each server's `audit.py` |
| Code analysis cannot read outside `TARGET_REPO_DIR`, and the repo is mounted read-only | `code-intel-server/config.py`, `docker-compose.yml` |
| Prometheus access is query-only | `observability-server/prometheus.py` |
| The chat UI inserts model output as text, never as HTML | `agent-core/api/static/js/dom.js`, tested in `tests/test_ui.py` |
| Containers run as non-root; compose publishes ports on localhost only | Dockerfiles, `docker-compose.yml` |

## Pipeline

Every push runs Gitleaks (secrets), Semgrep (SAST) and Trivy (dependencies, Terraform, images).
High and critical findings fail the build. Accepted findings live in `cicd/security/.trivyignore`,
each with a reason. Syft produces an SBOM per image. Cosign signing runs only once `ACR_*` secrets
are configured.

## Known gaps

- **No authentication.** Anyone who can reach the Agent Core can chat and approve actions. Do not
  expose it beyond localhost without an authenticating proxy.
- **The gate is in one place.** The infra server trusts its caller, so anything that can reach port
  8000 can apply without approval. A server-side approval token would close this.
- **Shared environment file.** Compose passes the whole `.env` to several containers, so each can see
  credentials it does not need. The model still cannot read them.
- **Secrets are in a local `.env`** (gitignored), not in Azure Key Vault.
- **Audit logs are plain files.** They are append-only by convention, not tamper-proof.
