# Security

> **Status:** Placeholder — expanded across Phases 2–5.

Security model for Gambit (see `PROJECT_VISION.md` §9). Planned coverage:

- **Least-privilege by design.** The LLM agent holds **no** raw cloud credentials — it only issues
  MCP tool calls to narrow, audited servers. Cloud credentials live only in the MCP server's
  environment.
- **Human-in-the-loop for destructive actions.** `terraform_apply` / `terraform_destroy` require
  explicit confirmation. In Phase 1 this gate lives in the Agent Core (a LangGraph `interrupt`
  node); a defense-in-depth MCP-side approval token is planned for Phase 2.
- **Secrets management.** Azure credentials come from a gitignored `.env` (Phase 1) and move to
  Azure Key Vault (Phase 2+). Nothing sensitive is committed or written to Terraform state in
  plaintext.
- **Supply chain (Phase 2).** Trivy / Semgrep / Gitleaks scanning, Syft SBOMs, Cosign image
  signing, Kyverno admission policies.
- **Auditability.** Every MCP tool call is logged (tool, params, timestamp, result status) — see the
  infra server's `audit.log`.
