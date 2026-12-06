# cicd/

CI/CD assets for Gambit.

![Delivery pipeline](../docs/images/pipeline.png)

> **Note on workflow location:** The runnable GitHub Actions workflow lives at the repository root
> in [`.github/workflows/ci.yml`](../.github/workflows/ci.yml) — that is the **authoritative** path,
> because GitHub Actions only auto-discovers workflows under the repo-root `.github/workflows/`.
> This `cicd/` directory holds the *other* CI/CD assets described in `PROJECT_VISION.md` §8.

- `azure-container-jobs/` — Azure Container Apps Jobs runner config (Phase 2, secondary runner target).
- `policies/` — Kyverno / OPA-Gatekeeper admission policies (Phase 2).

See [`PROJECT_VISION.md`](../PROJECT_VISION.md) for the full roadmap.
