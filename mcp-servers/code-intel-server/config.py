"""Configuration for the Gambit Code-Intel MCP server."""
from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

REPO_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(REPO_ROOT / ".env")

MCP_HOST = os.getenv("CODE_INTEL_MCP_HOST", "0.0.0.0")
MCP_PORT = int(os.getenv("CODE_INTEL_MCP_PORT", "8002"))

# analyze_repo paths must stay within this base (default: the repo root).
TARGET_REPO_DIR = Path(os.getenv("TARGET_REPO_DIR", str(REPO_ROOT)))

AUDIT_LOG_PATH = Path(os.getenv("AUDIT_LOG_PATH", str(REPO_ROOT / "audit.log")))


def resolve_repo_path(path: str) -> Path:
    """Resolve `path` and guard against escaping TARGET_REPO_DIR."""
    base = TARGET_REPO_DIR.resolve()
    raw = Path(path)
    candidate = raw.resolve() if raw.is_absolute() else (base / raw).resolve()
    if candidate != base and base not in candidate.parents:
        raise ValueError(f"path {path!r} escapes allowed base {base}")
    if not candidate.is_dir():
        raise ValueError(f"not a directory: {candidate}")
    return candidate
