"""Make the server modules importable from tests (component dir on sys.path)."""
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
