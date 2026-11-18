"""The diagrams themselves. Coordinates are on a 1400-wide canvas."""
from __future__ import annotations

from kit import (
    AMBER,
    BLUE,
    BURGUNDY,
    CHARGE,
    TEAL,
    VIOLET,
    bar,
    canvas,
    card,
    link,
    title,
    zone,
)


def architecture() -> str:
    lanes = [
        (40, "Infrastructure", VIOLET, "infra-server", "4 tools", ":8000", "terraform", "azure", "Azure", "network, AKS, IAM", "Terraform"),
        (376, "Code review", BLUE, "code-intel-server", "3 tools", ":8002", "python", "eslint", "Analysis engine", "Pylint, ESLint, patterns", "import"),
        (712, "Pipelines", TEAL, "cicd-server", "3 tools", ":8001", "githubactions", "github", "GitHub Actions", "runs, jobs, scans", "REST"),
        (1048, "Monitoring", AMBER, "observability-server", "3 tools", ":8003", "prometheus", "grafana", "Prometheus, Grafana", "metrics, alerts", "PromQL"),
    ]
    out = [title("Architecture", "The model holds no credentials and no shell. It can only call tools, and each server keeps its own audit log."),
           bar(40, 128, 420, 78, "gambit", "Chat UI", "plain web page, no build step", VIOLET),
           bar(490, 128, 420, 78, "ui:api", "HTTP API", "/chat and /confirm", BURGUNDY),
           bar(940, 128, 420, 78, "claude", "Claude", "or any LangChain chat model", AMBER),
           link([(250, 206), (250, 262)], VIOLET, "JSON"), link([(700, 206), (700, 262)], BURGUNDY, "JSON"),
           link([(1150, 268), (1150, 212)], AMBER, "messages, tool calls"),
           zone(40, 268, 1320, 128, "Agent Core :8080", BURGUNDY),
           bar(64, 306, 380, 72, "langgraph", "LangGraph", "decides which tool to call", BURGUNDY),
           bar(510, 306, 380, 72, "ui:shield", "Human gate", "apply and destroy stop here", CHARGE),
           bar(956, 306, 380, 72, "fastapi", "FastAPI", "chat, status and /metrics", TEAL)]
    for x, label, color, name, tools, port, mark, target, target_name, detail, protocol in lanes:
        cx = x + 156
        out += [link([(cx, 396), (cx, 456)], color, "MCP"), zone(x, 462, 312, 214, label, color),
                card(x + 24, 502, 264, 156, mark, name, (f"port {port}, audit.log",), tools, color),
                link([(cx, 676), (cx, 730)], color, protocol),
                bar(x, 736, 312, 78, target, target_name, detail, color)]
    return canvas(1400, 850, *out)


ALL = {
    "architecture": architecture,
}
