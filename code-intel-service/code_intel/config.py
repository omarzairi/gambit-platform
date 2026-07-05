"""Env-driven selection for the code-intel engine. Reads live env (test-friendly)."""
from __future__ import annotations

import os


def analyzer_name() -> str:
    return os.getenv("CODE_INTEL_ANALYZER", "heuristic")


def llm_provider() -> str:
    return os.getenv("LLM_PROVIDER", "anthropic")


def llm_model() -> str:
    return os.getenv("LLM_MODEL", "claude-sonnet-4-6")
