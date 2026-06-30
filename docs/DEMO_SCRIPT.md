# Demo Script

> **Status:** Placeholder — filled in as modules land.

The five end-to-end user journeys from `PROJECT_VISION.md` §6 double as the demo reel and the
integration-test suite:

1. "Provision me a staging environment"
2. "Ship this PR"
3. "A model just went live, keep an eye on it"
4. "Why is this DAG slow?"
5. "Is this codebase secure?"

**Phase 1 demo available today:** chat → the agent plans an AKS cluster via the Infra MCP server →
human confirmation gate → (with cloud credentials) apply → report back. See
[`ARCHITECTURE.md`](ARCHITECTURE.md) for the exact request/confirmation flow.
