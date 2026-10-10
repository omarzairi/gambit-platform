"""Which tools ran in the latest turn, so a reply can show its sources."""
from __future__ import annotations

from graph.build import DECLINED
from langchain_core.messages import HumanMessage, ToolMessage


def turn_steps(messages: list) -> list[dict]:
    """Tool results since the last human message, oldest first."""
    steps: list[dict] = []
    for msg in reversed(messages):
        if isinstance(msg, HumanMessage):
            break
        if isinstance(msg, ToolMessage):
            if msg.content == DECLINED:
                status = "declined"
            else:
                status = "error" if msg.status == "error" else "done"
            steps.append({"tool": msg.name or "unknown", "status": status})
    return steps[::-1]
