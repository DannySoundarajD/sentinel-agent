"""Resolve SENTINEL_HOME for standalone skill scripts.

Skill scripts may run outside the Sentinel process (system Python, nix env,
CI) where ``sentinel_constants`` is not importable.  This module provides the
same ``get_sentinel_home()`` contract without requiring it on ``sys.path``.

When ``sentinel_constants`` IS available it is used directly so profile
resolution and any future enhancements are picked up automatically.
"""

from __future__ import annotations

import os
from pathlib import Path

try:
    from sentinel_constants import get_sentinel_home as get_sentinel_home
except (ModuleNotFoundError, ImportError):

    def get_sentinel_home() -> Path:
        """Return the Sentinel home directory (default: ``~/.sentinel``)."""
        val = os.environ.get("SENTINEL_HOME", "").strip()
        return Path(val) if val else Path.home() / ".sentinel"
