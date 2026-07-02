"""Graph state.

`MessagesState` already provides a `messages` channel with the correct reducer
(`add_messages`), which is all the Phase 1 agent needs. Subclassed for clarity
and future extension (e.g. tracking known infra state / drift).
"""
from __future__ import annotations

from langgraph.graph import MessagesState


class AgentState(MessagesState):
    pass
