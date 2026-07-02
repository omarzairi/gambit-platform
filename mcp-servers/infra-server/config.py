"""Configuration for the Gambit Infra MCP server.

Loads settings from the environment (and a repo-root .env for local dev). All
values are overridable via environment variables so the same code runs locally
and inside Docker (where docker-compose injects the env directly).
"""
from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

# repo root = mcp-servers/infra-server/config.py -> parents[2]
REPO_ROOT = Path(__file__).resolve().parents[2]

# Load .env from the repo root for local dev. In Docker the vars are already in
# the environment (via env_file), so this is a harmless no-op.
load_dotenv(REPO_ROOT / ".env")

# Where the terraform environments live. Overridden to /infra inside Docker.
INFRA_DIR = Path(os.getenv("INFRA_DIR", str(REPO_ROOT / "infra")))

# MCP server bind address (0.0.0.0 so it is reachable across the compose network).
MCP_HOST = os.getenv("MCP_INFRA_HOST", "0.0.0.0")
MCP_PORT = int(os.getenv("MCP_INFRA_PORT", "8000"))

# Append-only audit log of every tool invocation.
AUDIT_LOG_PATH = Path(os.getenv("AUDIT_LOG_PATH", str(REPO_ROOT / "audit.log")))


def environment_dir(environment: str) -> Path:
    """Resolve and validate a terraform environment directory.

    Guards against path traversal — only a bare directory name directly under
    ``INFRA_DIR/environments`` is accepted.
    """
    if not environment or "/" in environment or "\\" in environment or ".." in environment:
        raise ValueError(f"Invalid environment name: {environment!r}")
    path = INFRA_DIR / "environments" / environment
    if not path.is_dir():
        raise ValueError(f"Unknown environment '{environment}' (expected a directory at {path})")
    return path


def terraform_env() -> dict[str, str]:
    """Environment passed to the terraform subprocess.

    Inherits the full process environment, which (via .env / docker env_file)
    already carries the ARM_* credentials and TF_VAR_* inputs the azurerm
    provider and modules expect. Secrets are never written to disk here.
    """
    return dict(os.environ)
