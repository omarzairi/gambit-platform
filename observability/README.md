# Observability

Prometheus and Grafana for the local stack, all as code. `docker compose up` starts both.

| Path | What it is |
|------|------------|
| `prometheus.yml` | scrape config (Agent Core `/metrics`) |
| `alerts/gambit.yml` | alert rules: agent down, high error rate, slow turns |
| `alerts/gambit_test.yaml` | unit tests for those rules, run in CI with `promtool test rules` |
| `dashboards/gambit-agent.json` | Grafana dashboard: turns, latency, tool calls, gate decisions |
| `grafana/provisioning/` | data source and dashboard provisioning |

Grafana is at <http://localhost:3000/d/gambit-agent> (view only, no login) and Prometheus at
<http://localhost:9090>. The agent reads the same data through
[`observability-server`](../mcp-servers/observability-server/README.md).

Not built yet: Alertmanager notifications, Airflow metrics and the
[remediation controller](remediation-controller/README.md).
