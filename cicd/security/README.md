# Security scanner config

Config for the gates in [`.github/workflows/security.yml`](../../.github/workflows/security.yml).

- `.gitleaks.toml` — Gitleaks ruleset (extends default) + allowlist for `.env.example`
  placeholders and template angle-bracket tokens.
- `.trivyignore` — accepted Trivy findings; every entry needs a justification.

Gates block on high severity: Trivy `HIGH,CRITICAL`, any Gitleaks secret, Semgrep
error-severity. Syft SBOM and Cosign signing are informational / conditional
(see the workflow).
