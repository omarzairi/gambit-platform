"""Put the server modules and the code_intel engine source on sys.path for tests.

Local dev runs Python 3.9, where `mcp` and the editable `code-intel-service`
install are unavailable; adding the engine source dir here lets the pure tool
logic (tools.py) import `code_intel` and be tested without installing anything.
"""
from __future__ import annotations

import os
import sys

_HERE = os.path.dirname(__file__)
sys.path.insert(0, _HERE)
sys.path.insert(0, os.path.abspath(os.path.join(_HERE, "..", "..", "code-intel-service")))
