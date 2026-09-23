# Demo script (about 10 minutes)

Before you start: set `ANTHROPIC_API_KEY`, `GITHUB_TOKEN`, `GITHUB_REPO` and the `ARM_*` variables in
`.env`, then run `docker compose up --build`. Open the chat at <http://localhost:8080> and Grafana at
<http://localhost:3000/d/gambit-agent>.

| # | Do this | What to point out |
|---|---------|-------------------|
| 1 | Ask "Plan the dev environment" | The plan is read-only, so it runs without approval |
| 2 | Ask "Apply it" | The graph pauses and shows the plan |
| 3 | Click **Deny** | Nothing ran. Show it: `docker compose exec infra-server cat /data/audit.log` has a plan and no apply |
| 4 | Ask "Is this codebase secure?" | One answer built from two servers: code-intel and CI/CD |
| 5 | Ask "Suggest refactors for agent-core/api/app.py" | Findings carry a file, line and severity |
| 6 | Ask "How did the last pipeline run go?" | Live data from GitHub Actions |
| 7 | Open Grafana | Your turns, the tool calls and the denial are on the dashboard |
| 8 | Ask "Are any alerts firing?" | The agent reads the same Prometheus data |

To show an alert, run `docker compose stop agent-core`, wait about 90 seconds and open
<http://localhost:9090/alerts>. `AgentCoreDown` is firing. Start it again and ask "Did any alerts
fire in the last hour?".

Approving step 2 for real creates billable Azure resources. Ask Gambit to destroy the environment
afterwards.

No Azure account? Skip steps 1 to 3 and start at step 4.

## Not demoable yet

The model-monitoring and Airflow journeys in [`PROJECT_VISION.md`](../PROJECT_VISION.md) §6 depend on
parts that aren't built.
