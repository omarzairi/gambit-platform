"""Put the agent-core root on sys.path so tests can import graph/, mcp_client/, config."""
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
