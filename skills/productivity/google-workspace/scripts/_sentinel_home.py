"""Resolve SENTINEL_HOME for standalone skill scripts.

Skill scripts may run outside the Sentinel process (e.g. system Python,
nix env, CI) where ``sentinel_constants`` is not importable.  This module
provides the same ``get_sentinel_home()`` and ``display_sentinel_home()``
contracts as ``sentinel_constants`` without requiring it on ``sys.path``.

When ``sentinel_constants`` IS available it is used directly so that any
future enhancements (profile resolution, Docker detection, etc.) are
picked up automatically.  The fallback path replicates the core logic
from ``sentinel_constants.py`` using only the stdlib.

All scripts under ``google-workspace/scripts/`` should import from here
instead of duplicating the ``SENTINEL_HOME = Path(os.getenv(...))`` pattern.
"""

from __future__ import annotations

import os
from pathlib import Path

try:
    from sentinel_constants import display_sentinel_home as display_sentinel_home
    from sentinel_constants import get_sentinel_home as get_sentinel_home
except (ModuleNotFoundError, ImportError):

    def get_sentinel_home() -> Path:
        """Return the Sentinel home directory (default: ~/.sentinel).

        Mirrors ``sentinel_constants.get_sentinel_home()``."""
        val = os.environ.get("SENTINEL_HOME", "").strip()
        return Path(val) if val else Path.home() / ".sentinel"

    def display_sentinel_home() -> str:
        """Return a user-friendly ``~/``-shortened display string.

        Mirrors ``sentinel_constants.display_sentinel_home()``."""
        home = get_sentinel_home()
        try:
            return "~/" + str(home.relative_to(Path.home()))
        except ValueError:
            return str(home)
