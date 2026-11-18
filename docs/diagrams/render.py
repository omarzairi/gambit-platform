"""Render every diagram to docs/images/.

    pip install pillow
    python docs/diagrams/render.py [path/to/chrome]
"""
from __future__ import annotations

import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import diagrams
from kit import STATIC
from PIL import Image

OUT = Path(__file__).resolve().parents[1] / "images"


def render(name: str, svg: str, chrome: str) -> None:
    width, height = re.search(r'width="(\d+)" height="(\d+)"', svg).groups()
    fonts = (STATIC / "css" / "fonts.css").read_text(encoding="utf-8")
    fonts = fonts.replace("../fonts/", (STATIC / "fonts").as_uri() + "/")
    with tempfile.TemporaryDirectory() as tmp:
        page = Path(tmp) / "page.html"
        shot = Path(tmp) / "shot.png"
        page.write_text(f"<meta charset=utf-8><style>{fonts}body{{margin:0}}svg{{display:block}}</style>{svg}", encoding="utf-8")
        subprocess.run([chrome, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--allow-file-access-from-files",
                        f"--user-data-dir={tmp}/profile", "--force-device-scale-factor=2", "--virtual-time-budget=3000",
                        f"--window-size={int(width) + 60},{int(height) + 200}", f"--screenshot={shot}", page.as_uri()],
                       check=True, capture_output=True, timeout=60)
        # Chrome's window is larger than its viewport, so shoot big and crop.
        with Image.open(shot) as image:
            image.convert("RGB").crop((0, 0, int(width) * 2, int(height) * 2)).save(OUT / f"{name}.png", optimize=True)


if __name__ == "__main__":
    browser = sys.argv[1] if len(sys.argv) > 1 else shutil.which("google-chrome") or shutil.which("chromium")
    if not browser:
        sys.exit("Chrome not found. Pass its path as the first argument.")
    for diagram, draw in diagrams.ALL.items():
        render(diagram, draw(), browser)
        print(f"{diagram}.png")
