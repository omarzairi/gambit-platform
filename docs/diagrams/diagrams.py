"""The diagrams themselves. Coordinates are on a 1400-wide canvas."""
from __future__ import annotations

from kit import (
    AMBER,
    BLUE,
    BURGUNDY,
    CHARGE,
    GREEN,
    MUTED,
    PLUM,
    STATIC,
    TEAL,
    VIOLET,
    bar,
    canvas,
    card,
    icon,
    link,
    pill,
    text,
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


def approval() -> str:
    def step(x, mark, name, lines, color, tag=None):
        return card(x, 212, 220, 172, mark, name, lines, tag, color)
    return canvas(
        1400, 610, title("Nothing changes without a yes", "The gate is an edge in the graph, not a line in the prompt, so the model cannot talk its way past it."),
        zone(24, 164, 510, 246, "Runs on its own", GREEN), zone(574, 164, 252, 246, "Waits for you", CHARGE, dashed=True),
        zone(866, 164, 510, 246, "Only after approval", BURGUNDY),
        step(40, "gambit", "You ask", ("“Set up the dev", "environment”"), VIOLET), step(298, "terraform", "Plan", ("read-only", "shows every change"), VIOLET, "terraform plan"),
        step(590, "ui:shield", "Human gate", ("graph pauses here", "plan is on screen"), CHARGE, "interrupt"),
        step(882, "terraform", "Apply", ("real resources", "change now"), BURGUNDY, "terraform apply"), step(1140, "ui:check", "Report", ("what changed,", "logged to audit.log"), GREEN),
        link([(260, 298), (292, 298)], VIOLET), link([(518, 298), (584, 298)], VIOLET),
        link([(810, 298), (876, 298)], GREEN), link([(1102, 298), (1134, 298)], BURGUNDY),
        link([(700, 384), (700, 476)], CHARGE, "Deny", (714, 446)),
        bar(490, 482, 420, 80, "ui:x", "Nothing runs", "the agent is told no and says so", CHARGE),
        text(40, 520, "Tested end to end", 17, weight=700, anchor="start"),
        text(40, 544, "test_gate.py runs the compiled graph and checks", 14.5, MUTED, anchor="start"),
        text(40, 565, "that nothing executes before a yes or after a no.", 14.5, MUTED, anchor="start"))


def pipeline() -> str:
    def job(x, y, mark, name, detail, color):
        return bar(x, y, 292, 68, mark, name, detail, color)
    build = [("python", "Python tests", "six components"), ("ui:check", "Lint and UI tests", "Ruff, node --test"),
             ("terraform", "Terraform", "fmt and validate"), ("prometheus", "Alert rules", "unit tested"), ("docker", "Docker", "build, then load each app")]
    scan = [("ui:search", "Gitleaks", "secrets in history"), ("ui:shield", "Semgrep", "static analysis"),
            ("trivy", "Trivy", "dependencies"), ("trivy", "Trivy", "Terraform"), ("trivy", "Trivy and Syft", "images and SBOM")]
    out = [title("Every push is checked", "Three workflows run in parallel. A high-severity finding in any of them fails the pull request."),
           bar(40, 346, 230, 78, "github", "Push or PR", "any branch", PLUM),
           zone(340, 168, 328, 454, "CI", BLUE), zone(704, 168, 328, 454, "Security", BURGUNDY), zone(1068, 168, 292, 232, "Pull requests only", VIOLET),
           link([(155, 346), (155, 136), (868, 136), (868, 162)], PLUM), link([(155, 346), (155, 136), (1214, 136), (1214, 162)], PLUM),
           link([(270, 385), (334, 385)], PLUM), link([(1032, 561), (1062, 561)], BURGUNDY),
           card(1084, 208, 260, 176, "gambit", "Gambit reviews itself", ("inline comments,", "blocks high severity"), "code_intel", VIOLET),
           zone(1068, 432, 292, 190, "On main, after security", MUTED, dashed=True), card(1084, 470, 260, 136, "azure", "Sign and push", ("Cosign to Azure registry,", "off until secrets are set"), None, BLUE)]
    out += [job(358, 208 + i * 80, *row, BLUE) for i, row in enumerate(build)]
    out += [job(722, 208 + i * 80, *row, BURGUNDY) for i, row in enumerate(scan)]
    return canvas(1400, 652, *out)


def review() -> str:
    def step(x, mark, name, lines, color, tag=None):
        return card(x, 150, 232, 176, mark, name, lines, tag, color)
    return canvas(
        1400, 470, title("How a review works", "The verdict that blocks a merge is deterministic. The model can add advice, but it never decides."),
        step(40, "github", "Diff or repo", ("from a pull request", "or from chat"), PLUM), step(312, "python", "Split and retrieve", ("by function and class,", "most relevant first"), BLUE, "chunks"),
        step(584, "eslint", "Analyze", ("Pylint, ESLint and", "security patterns"), VIOLET, "offline"), step(856, "ui:search", "Findings", ("file, line, severity", "and suggested patch"), BURGUNDY, "structured"),
        step(1128, "ui:shield", "Verdict", ("high or critical", "blocks the merge"), CHARGE, "same every time"),
        *(link([(x, 238), (x + 34, 238)], c) for x, c in ((272, PLUM), (544, BLUE), (816, VIOLET), (1088, BURGUNDY))),
        bar(524, 372, 352, 72, "claude", "Claude, optional", "adds advice, never blocks", AMBER), link([(700, 372), (700, 332)], AMBER, dashed=True),
        pill(1244, 344, "posted on the PR", CHARGE))


def banner() -> str:
    marks = ("claude", "langgraph", "mcp", "terraform", "azure", "githubactions", "prometheus", "grafana", "docker")
    art = "".join(
        f'<g transform="translate({812 + i * 134} {74 + (i - 1.5) ** 2 * 9}) rotate({(i - 1.5) * 7} 68 220)">'
        f'<rect width="150" height="222" rx="13" fill="#fdfcfe"/><clipPath id="c{i}"><rect x="8" y="8" width="134" height="206" rx="7"/></clipPath>'
        f'<image x="8" y="8" width="134" height="206" preserveAspectRatio="xMidYMid slice" clip-path="url(#c{i})" href="{(STATIC / "cards" / name).as_uri()}.webp"/></g>'
        for i, name in enumerate(("infrastructure", "code-review", "pipelines", "monitoring")))
    logos = "".join(f'<rect x="{56 + i * 54}" y="262" width="42" height="42" rx="11" fill="#fdfcfe"/>' + icon(m, 65 + i * 54, 271, 24)
                    for i, m in enumerate(marks))
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="1400" height="360" viewBox="0 0 1400 360"><rect width="1400" height="360" fill="{PLUM}"/>'
            + icon("gambit", 50, 46, 66) + text(128, 98, "Gambit", 58, "#fdfcfe", 750, "start", "Bricolage Grotesque")
            + text(56, 164, "An AI agent that runs your platform.", 28, "#fdfcfe", 600, "start")
            + text(56, 204, "It plans, reviews and watches. You approve every infrastructure change.", 21, "#d9bfd3", anchor="start") + logos + art + "</svg>")


ALL = {
    "banner": banner,
    "architecture": architecture,
    "approval-flow": approval,
    "pipeline": pipeline,
    "code-review": review,
}
