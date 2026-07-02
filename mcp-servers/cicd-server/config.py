"""Configuration for the Gambit CI/CD MCP server."""
from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

REPO_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(REPO_ROOT / ".env")

GITHUB_TOKEN = os.getenv("GITHUB_TOKEN", "")
GITHUB_REPO = os.getenv("GITHUB_REPO", "")  # "owner/repo"

MCP_HOST = os.getenv("CICD_MCP_HOST", "0.0.0.0")
MCP_PORT = int(os.getenv("CICD_MCP_PORT", "8001"))

AUDIT_LOG_PATH = Path(os.getenv("AUDIT_LOG_PATH", str(REPO_ROOT / "audit.log")))
