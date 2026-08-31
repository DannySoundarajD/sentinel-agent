"""The decomposed command modules stay lazy after `import sentinel_cli.main`.

The main.py decomposition re-exports the sessions/update/dashboard command
surface from sentinel_cli.main so argparse wiring and monkeypatches keep
resolving. Those re-exports must not import the modules eagerly: every
`sentinel` invocation (including `sentinel --version`) would pay for update_cmd's
dependency chain (jwt, click, ...) even when no subcommand runs.
"""

import subprocess
import sys
import textwrap

import sentinel_cli.main


def test_importing_main_does_not_import_command_modules():
    code = textwrap.dedent(
        """
        import sys
        import sentinel_cli.main  # noqa: F401
        loaded = [
            m
            for m in (
                "sentinel_cli.update_cmd",
                "sentinel_cli.sessions_cmd",
                "sentinel_cli.dashboard_procs",
            )
            if m in sys.modules
        ]
        assert not loaded, f"eagerly imported: {loaded}"
        """
    )
    result = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert result.returncode == 0, result.stderr


def test_lazy_reexports_resolve_to_real_objects():
    import sentinel_cli.dashboard_procs
    import sentinel_cli.sessions_cmd
    import sentinel_cli.update_cmd

    assert sentinel_cli.main.cmd_sessions is sentinel_cli.sessions_cmd.cmd_sessions
    assert (
        sentinel_cli.main._cmd_update_impl is sentinel_cli.update_cmd._cmd_update_impl
    )
    assert (
        sentinel_cli.main._scan_dashboard_processes
        is sentinel_cli.dashboard_procs._scan_dashboard_processes
    )
    # Back-compat alias resolves to the kill helper.
    assert (
        sentinel_cli.main._warn_stale_dashboard_processes
        is sentinel_cli.dashboard_procs._kill_stale_dashboard_processes
    )


def test_lazy_reexports_accept_monkeypatch(monkeypatch):
    sentinel = object()
    monkeypatch.setattr("sentinel_cli.main._cmd_update_impl", sentinel)
    assert sentinel_cli.main._cmd_update_impl is sentinel
