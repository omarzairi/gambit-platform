from __future__ import annotations

from pathlib import PurePosixPath

import config


def test_repo_root_for_source_tree_layout():
    """<root>/mcp-servers/<name>/config.py resolves to <root>."""
    path = PurePosixPath("/repo/mcp-servers/observability-server/config.py")
    assert config._repo_root_for(path) == PurePosixPath("/repo")


def test_repo_root_for_container_layout():
    """In the image the module is /app/config.py, which has no grandparent.

    parents[2] would raise IndexError and the container would fail to start.
    """
    assert config._repo_root_for(PurePosixPath("/app/config.py")) == PurePosixPath("/app")
