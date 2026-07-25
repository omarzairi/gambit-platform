"""Configuration for the Gambit CI/CD MCP server."""
from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv


def _repo_root_for(path):
    """Repo root for a server module at <root>/mcp-servers/<name>/config.py.

    Containers copy the server to /app, whose only parents are /app and / — so
    parents[2] would raise IndexError and the image would crash on import. Fall
    back to the module's own directory, which is the right base inside a container.
    """
    parents = path.parents
    return parents[2] if len(parents) > 2 else path.parent


REPO_ROOT = _repo_root_for(Path(__file__).resolve())
load_dotenv(REPO_ROOT / ".env")

GITHUB_TOKEN = os.getenv("GITHUB_TOKEN", "")
GITHUB_REPO = os.getenv("GITHUB_REPO", "")  # "owner/repo"

MCP_HOST = os.getenv("CICD_MCP_HOST", "0.0.0.0")
MCP_PORT = int(os.getenv("CICD_MCP_PORT", "8001"))

AUDIT_LOG_PATH = Path(os.getenv("AUDIT_LOG_PATH", str(REPO_ROOT / "audit.log")))
