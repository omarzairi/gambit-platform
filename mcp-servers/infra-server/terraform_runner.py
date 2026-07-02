"""Thin, auditable wrapper around the terraform CLI.

Each function shells out to ``terraform`` in a specific environment directory and
returns a :class:`CommandResult`. No terraform flags are taken from the LLM — the
tool layer chooses them — which keeps the surface narrow and predictable.
"""
from __future__ import annotations

import subprocess
from dataclasses import dataclass
from pathlib import Path

import config


@dataclass
class CommandResult:
    returncode: int
    stdout: str
    stderr: str


def _run(args: list[str], cwd: Path) -> CommandResult:
    """Run `terraform <args>` in `cwd`, capturing output. Never raises."""
    try:
        proc = subprocess.run(
            ["terraform", *args],
            cwd=str(cwd),
            env=config.terraform_env(),
            capture_output=True,
            text=True,
        )
        return CommandResult(proc.returncode, proc.stdout, proc.stderr)
    except FileNotFoundError:
        return CommandResult(127, "", "terraform CLI not found on PATH")


def ensure_init(env_dir: Path) -> CommandResult | None:
    """Run `terraform init` if the environment has not been initialized yet."""
    if (env_dir / ".terraform").exists():
        return None
    return _run(["init", "-input=false", "-no-color"], env_dir)


def plan(env_dir: Path) -> CommandResult:
    return _run(["plan", "-input=false", "-no-color"], env_dir)


def apply(env_dir: Path) -> CommandResult:
    return _run(["apply", "-auto-approve", "-input=false", "-no-color"], env_dir)


def destroy(env_dir: Path) -> CommandResult:
    return _run(["destroy", "-auto-approve", "-input=false", "-no-color"], env_dir)


def state_show(env_dir: Path, address: str = "") -> CommandResult:
    """Show a single resource's state, or list all addresses when none is given."""
    if address:
        return _run(["state", "show", "-no-color", address], env_dir)
    return _run(["state", "list"], env_dir)
