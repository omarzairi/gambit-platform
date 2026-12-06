"""Fail when a doc references a missing file, or a diagram no longer draws."""
from __future__ import annotations

import re
import subprocess
import sys
import xml.etree.ElementTree as ET  # noqa: S405 — parses our own output
from pathlib import Path

import diagrams

ROOT = Path(__file__).resolve().parents[2]
LINK = re.compile(r'(?:\]\(|src=")(?!https?:|#|mailto:)([^)#"\s]+)')


def problems() -> list[str]:
    found = []
    listed = subprocess.run(["git", "ls-files", "*.md"], cwd=ROOT, capture_output=True, text=True, check=True)
    for doc in (ROOT / name for name in listed.stdout.splitlines()):
        for target in LINK.findall(doc.read_text(encoding="utf-8")):
            if not (doc.parent / target).exists():
                found.append(f"{doc.relative_to(ROOT)}: missing {target}")
    for name, draw in diagrams.ALL.items():
        ET.fromstring(draw())
        if not (ROOT / "docs" / "images" / f"{name}.png").is_file():
            found.append(f"{name}.png has not been rendered")
    return found


if __name__ == "__main__":
    issues = problems()
    print("\n".join(issues) or "Docs are consistent.")
    sys.exit(bool(issues))
