"""Configuration for the Gambit Agent Core.

The LLM provider is pluggable: `LLM_PROVIDER` + `LLM_MODEL` are passed to
LangChain's `init_chat_model`, so swapping providers is a config change, not a
code change.
"""
from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

REPO_ROOT = Path(__file__).resolve().parents[1]
load_dotenv(REPO_ROOT / ".env")

# --- LLM (pluggable) ---
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "anthropic")
LLM_MODEL = os.getenv("LLM_MODEL", "claude-sonnet-4-6")

# --- MCP wiring ---
MCP_INFRA_URL = os.getenv("MCP_INFRA_URL", "http://localhost:8000/mcp")
CICD_MCP_URL = os.getenv("CICD_MCP_URL", "http://localhost:8001/mcp")
CODE_INTEL_MCP_URL = os.getenv("CODE_INTEL_MCP_URL", "http://localhost:8002/mcp")
OBSERVABILITY_MCP_URL = os.getenv("OBSERVABILITY_MCP_URL", "http://localhost:8003/mcp")

# --- API server ---
AGENT_HOST = os.getenv("AGENT_HOST", "0.0.0.0")
AGENT_PORT = int(os.getenv("AGENT_PORT", "8080"))
