"""Configuration for the Gambit Infra MCP server.

Loads settings from the environment (and a repo-root .env for local dev). All
values are overridable via environment variables so the same code runs locally
and inside Docker (where docker-compose injects the env directly).
"""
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
