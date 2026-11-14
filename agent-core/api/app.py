"""FastAPI app exposing the Gambit Agent Core.

Endpoints:
- POST /chat     {thread_id, message}   -> runs the graph for a thread.
- POST /confirm  {thread_id, decision}  -> resumes a paused graph (HITL gate).
- GET  /health
- GET  /servers  Which MCP servers are reachable.
- GET  /metrics  Prometheus exposition.
- GET  /         Chat UI (static files in api/static).

The human-in-the-loop gate means a single logical turn can span two HTTP calls:
`/chat` may return `status="awaiting_confirmation"`; the caller then POSTs
`/confirm` with the same `thread_id` to resume. State is kept per `thread_id` by
the graph's checkpointer (in-memory for Phase 1 — single process).
"""
from __future__ import annotations

import asyncio
import mimetypes
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import config
import metrics
from fastapi import FastAPI, HTTPException, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from graph.build import build_graph
from langchain_core.messages import AIMessage, HumanMessage
from langgraph.types import Command
from mcp_client.client import load_tools
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from pydantic import BaseModel

from api.servers import server_status
from api.steps import turn_steps


class ChatRequest(BaseModel):
    thread_id: str
    message: str


class ConfirmRequest(BaseModel):
    thread_id: str
    decision: str


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.graph = None
    app.state.graph_lock = asyncio.Lock()
    yield


app = FastAPI(title="Gambit Agent Core", version="1.0.0", lifespan=lifespan)

# Python reads types from the OS. Windows often maps .js to text/plain, and
# browsers refuse to run modules served that way.
for _type, _suffix in (
    ("text/javascript", ".js"), ("image/webp", ".webp"), ("font/woff2", ".woff2"),
):
    mimetypes.add_type(_type, _suffix)

STATIC_DIR = Path(__file__).resolve().parent / "static"
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


async def _get_graph(app: FastAPI):
    """Lazily build the graph on first use (so /health works before MCP is up)."""
    if app.state.graph is None:
        async with app.state.graph_lock:
            if app.state.graph is None:
                try:
                    tools = await load_tools()
                except Exception as exc:  # MCP server unreachable, etc.
                    raise HTTPException(
                        status_code=503,
                        detail=f"Could not connect to the MCP servers: {exc}",
                    ) from exc
                app.state.graph = build_graph(tools)
    return app.state.graph


def _last_ai_text(result: dict[str, Any]) -> str:
    for msg in reversed(result.get("messages", [])):
        if isinstance(msg, AIMessage):
            content = msg.content
            if isinstance(content, list):
                return "\n".join(
                    part.get("text", "") if isinstance(part, dict) else str(part)
                    for part in content
                ).strip()
            return str(content).strip()
    return ""


async def _respond(graph, inputs, thread_id: str) -> dict[str, Any]:
    cfg = {"configurable": {"thread_id": thread_id}}
    try:
        result = await graph.ainvoke(inputs, cfg)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Agent error: {exc}") from exc

    steps = turn_steps(result.get("messages", []))
    interrupts = result.get("__interrupt__")
    if not interrupts:
        snapshot = await graph.aget_state(cfg)
        interrupts = getattr(snapshot, "interrupts", None)

    if interrupts:
        first = interrupts[0]
        value = getattr(first, "value", first)
        return {"status": "awaiting_confirmation", "thread_id": thread_id, "interrupt": value, "steps": steps}

    return {"status": "complete", "thread_id": thread_id, "response": _last_ai_text(result), "steps": steps}


async def _turn(endpoint: str, inputs, thread_id: str) -> dict[str, Any]:
    """Run one turn and record its outcome and duration."""
    started = time.perf_counter()
    outcome = "error"
    try:
        graph = await _get_graph(app)
        result = await _respond(graph, inputs, thread_id)
        outcome = result["status"]
        return result
    finally:
        metrics.TURNS.labels(endpoint=endpoint, outcome=outcome).inc()
        metrics.TURN_SECONDS.labels(endpoint=endpoint).observe(time.perf_counter() - started)


@app.get("/servers")
async def servers():
    return await server_status()


@app.get("/metrics")
async def prometheus_metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.get("/", include_in_schema=False)
async def index():
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.post("/chat")
async def chat(req: ChatRequest):
    return await _turn("chat", {"messages": [HumanMessage(content=req.message)]}, req.thread_id)


@app.post("/confirm")
async def confirm(req: ConfirmRequest):
    return await _turn("confirm", Command(resume=req.decision), req.thread_id)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host=config.AGENT_HOST, port=config.AGENT_PORT)
