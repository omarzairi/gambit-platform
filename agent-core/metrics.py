"""Prometheus metrics for the Agent Core, served at /metrics."""
from __future__ import annotations

from prometheus_client import Counter, Histogram

TURNS = Counter(
    "gambit_agent_turns",
    "Agent turns by endpoint and outcome (complete, awaiting_confirmation, error).",
    ["endpoint", "outcome"],
)
TURN_SECONDS = Histogram(
    "gambit_agent_turn_duration_seconds",
    "Wall time of one agent turn, including model and tool calls.",
    ["endpoint"],
    buckets=(0.5, 1, 2.5, 5, 10, 30, 60, 120, 300, 600),
)
TOOL_CALLS = Counter(
    "gambit_agent_tool_calls_requested",
    "Tool calls the model requested. Gated calls count here even if later denied.",
    ["tool"],
)
GATE_DECISIONS = Counter(
    "gambit_agent_gate_decisions",
    "Human decisions at the confirmation gate.",
    ["decision"],
)


def count_tool_calls(tool_calls: list, known_tools: set) -> None:
    """Count requested calls. Unknown names share one label so that a model
    inventing tool names cannot create unbounded time series."""
    for call in tool_calls:
        name = call["name"]
        TOOL_CALLS.labels(tool=name if name in known_tools else "unknown").inc()
