# MCP Server: Observability

Read-only Prometheus access for the agent. FastMCP over streamable-HTTP (`:8003`, `/mcp`);
every call is appended to `audit.log`.

| Tool | Prometheus API | Purpose |
|------|----------------|---------|
| `query_metrics(promql)` | `/api/v1/query` | instant query, at most 50 series |
| `get_alerts()` | `/api/v1/alerts` | alerts pending or firing now |
| `get_alert_history(hours=24)` | `/api/v1/query_range` | what fired recently and for how long |

The server cannot change anything, so the Agent Core does not gate these tools.

## Configuration (env)

| Var | Default |
|-----|---------|
| `PROMETHEUS_URL` | `http://localhost:9090` |
| `OBSERVABILITY_MCP_HOST` / `OBSERVABILITY_MCP_PORT` | `0.0.0.0` / `8003` |

## Test

    pip install -r requirements.txt
    pytest        # HTTP is stubbed; no Prometheus needed

Not built yet: `get_dag_status`, `restart_task` and `trigger_rollback`, which need Airflow and
ArgoCD running on a cluster.
