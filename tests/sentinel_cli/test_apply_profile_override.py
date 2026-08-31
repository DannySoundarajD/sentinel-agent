"""Regression tests for _apply_profile_override SENTINEL_HOME guard (issue #22502).

When SENTINEL_HOME is set to the sentinel root (e.g. systemd hardcodes
SENTINEL_HOME=/root/.sentinel), _apply_profile_override must still read
active_profile and update SENTINEL_HOME to the profile directory.

When SENTINEL_HOME is already a profile directory (.../profiles/<name>),
_apply_profile_override must trust it and return without re-reading
active_profile (child-process inheritance contract).
"""

from __future__ import annotations

import os
import sys
from pathlib import Path
from types import SimpleNamespace


def _run_apply_profile_override(
    tmp_path, monkeypatch, *, sentinel_home: str | None, active_profile: str | None,
    argv: list[str] | None = None,
):
    """Run _apply_profile_override in isolation.

    Returns the value of os.environ["SENTINEL_HOME"] after the call,
    or None if unset.
    """
    sentinel_root = tmp_path / ".sentinel"
    sentinel_root.mkdir(parents=True, exist_ok=True)

    if active_profile is not None:
        (sentinel_root / "active_profile").write_text(active_profile)

    if active_profile and active_profile != "default":
        (sentinel_root / "profiles" / active_profile).mkdir(parents=True, exist_ok=True)

    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    if sentinel_home is not None:
        monkeypatch.setenv("SENTINEL_HOME", sentinel_home)
    else:
        monkeypatch.delenv("SENTINEL_HOME", raising=False)

    monkeypatch.setattr(sys, "argv", argv or ["sentinel", "gateway", "start"])

    from sentinel_cli.main import _apply_profile_override
    _apply_profile_override()

    return os.environ.get("SENTINEL_HOME")


class TestApplyProfileOverrideSentinelHomeGuard:
    """Regression guard for issue #22502.

    Verifies that SENTINEL_HOME pointing to the sentinel root does NOT suppress
    the active_profile check, while SENTINEL_HOME already pointing to a
    profile directory IS trusted as-is.
    """

    def test_sentinel_home_at_root_with_active_profile_is_redirected(
        self, tmp_path, monkeypatch
    ):
        """SENTINEL_HOME=/root/.sentinel + active_profile=coder must redirect
        SENTINEL_HOME to .../profiles/coder.

        Bug scenario from #22502: systemd sets SENTINEL_HOME to the sentinel root
        and the user switches to a profile via `sentinel profile use`.
        Before the fix, the guard returned early and active_profile was ignored.
        """
        sentinel_root = tmp_path / ".sentinel"
        sentinel_root.mkdir(parents=True, exist_ok=True)

        result = _run_apply_profile_override(
            tmp_path,
            monkeypatch,
            sentinel_home=str(sentinel_root),
            active_profile="coder",
        )

        assert result is not None, "SENTINEL_HOME must be set after profile redirect"
        assert "profiles" in result, (
            f"Expected SENTINEL_HOME to point into profiles/ dir, got: {result!r}"
        )
        assert result.endswith("coder"), (
            f"Expected SENTINEL_HOME to end with 'coder', got: {result!r}"
        )


    def test_sudo_explicit_profile_resolves_invoking_users_profile(self, tmp_path, monkeypatch):
        """sudo elias ... should resolve `-p elias` under SUDO_USER, not root."""
        root_home = tmp_path / "root"
        user_home = tmp_path / "home" / "sentinel"
        profile_dir = user_home / ".sentinel" / "profiles" / "elias"
        profile_dir.mkdir(parents=True, exist_ok=True)
        (root_home / ".sentinel").mkdir(parents=True, exist_ok=True)

        monkeypatch.setattr(Path, "home", lambda: root_home)
        monkeypatch.setenv("SUDO_USER", "sentinel")
        monkeypatch.delenv("SENTINEL_HOME", raising=False)
        monkeypatch.setattr(os, "geteuid", lambda: 0, raising=False)
        monkeypatch.setattr(sys, "argv", ["sentinel", "-p", "elias", "gateway", "install", "--system"])

        import pwd

        monkeypatch.setattr(pwd, "getpwnam", lambda name: SimpleNamespace(pw_dir=str(user_home)))

        from sentinel_cli.main import _apply_profile_override
        _apply_profile_override()

        assert os.environ.get("SENTINEL_HOME") == str(profile_dir)
        assert sys.argv == ["sentinel", "gateway", "install", "--system"]




class TestSupervisedChildIgnoresStickyProfile:
    """The reserved default gateway s6 slot must not follow active_profile.

    Inside the Docker s6 image the ``gateway-default`` service slot runs a
    bare ``sentinel gateway run`` (no ``-p``) to mean "the root SENTINEL_HOME
    profile". The run-script exports ``SENTINEL_S6_SUPERVISED_CHILD=1``.
    Without a guard, ``_apply_profile_override`` would read the sticky
    ``active_profile`` file (set by e.g. the dashboard profile switcher) and
    redirect the reserved default gateway into that profile — producing a
    duplicate gateway for the active profile and no real default gateway.
    """


    def test_non_supervised_run_still_follows_active_profile(
        self, tmp_path, monkeypatch
    ):
        """Without the sentinel, a normal `sentinel gateway run` still honors
        active_profile — the guard is scoped strictly to supervised children."""
        result = _run_apply_profile_override(
            tmp_path,
            monkeypatch,
            sentinel_home=None,
            active_profile="briefer",
            argv=["sentinel", "gateway", "run"],
        )

        assert result is not None
        assert result.endswith("briefer")

    def test_supervised_named_profile_flag_still_wins(self, tmp_path, monkeypatch):
        """A supervised named-profile slot passes ``-p <name>`` explicitly;
        that must still resolve (the sentinel guard only skips the sticky
        active_profile fallback, never an explicit flag)."""
        sentinel_root = tmp_path / ".sentinel"
        sentinel_root.mkdir(parents=True, exist_ok=True)
        (sentinel_root / "active_profile").write_text("briefer")
        (sentinel_root / "profiles" / "briefer").mkdir(parents=True, exist_ok=True)
        (sentinel_root / "profiles" / "coder").mkdir(parents=True, exist_ok=True)

        monkeypatch.setattr(Path, "home", lambda: tmp_path)
        monkeypatch.delenv("SENTINEL_HOME", raising=False)
        monkeypatch.setenv("SENTINEL_S6_SUPERVISED_CHILD", "1")
        monkeypatch.setattr(sys, "argv", ["sentinel", "-p", "coder", "gateway", "run"])

        from sentinel_cli.main import _apply_profile_override
        _apply_profile_override()

        result = os.environ.get("SENTINEL_HOME")
        assert result is not None
        assert result.endswith("coder")

