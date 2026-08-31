#!/usr/bin/env python3
"""Windows TUI installer/launcher for Sentinel.

Builds a local .exe bundle with PyInstaller and then runs the project in TUI dev mode.
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parent


def run(cmd: list[str], cwd: Path | None = None, env: dict[str, str] | None = None, check: bool = True) -> subprocess.CompletedProcess:
    print(f"\n>> {' '.join(cmd)}")
    result = subprocess.run(cmd, cwd=str(cwd) if cwd else None, env=env, text=True)
    if check and result.returncode != 0:
        raise RuntimeError(f"Command failed ({result.returncode}): {' '.join(cmd)}")
    return result


def ensure_python_venv(repo_root: Path) -> Path:
    venv_dir = repo_root / ".venv"
    if not venv_dir.exists():
        py = shutil.which("py") or shutil.which("python")
        if py is None:
            raise RuntimeError("Python is not installed or not on PATH.")
        run([py, "-m", "venv", str(venv_dir)], cwd=repo_root)

    exe = venv_dir / "Scripts" / "python.exe"
    if not exe.exists():
        exe = venv_dir / "bin" / "python"
    if not exe.exists():
        raise RuntimeError(f"Virtualenv Python not found: {venv_dir}")
    return exe


def ensure_node() -> None:
    node = shutil.which("node")
    if node:
        version = run([node, "-v"], check=False)
        if version.returncode == 0:
            print(f"Node detected: {version.stdout.strip()}")
            return

    if os.name == "nt":
        winget = shutil.which("winget")
        if winget:
            print("Node.js not found. Installing via winget...")
            run([winget, "install", "--id", "OpenJS.NodeJS.LTS", "--accept-source-agreements", "--accept-package-agreements", "--silent"])
            return

    raise RuntimeError("Node.js 22+ is required. Install it and re-run this installer.")


def install_python_project(venv_python: Path) -> None:
    run([str(venv_python), "-m", "pip", "install", "--upgrade", "pip", "setuptools", "wheel"])
    run([str(venv_python), "-m", "pip", "install", "-e", ".[dev]"])


def install_tui_dependencies(repo_root: Path) -> None:
    run(["npm", "install", "--workspace", "ui-tui", "--include=dev", "--silent", "--no-fund", "--no-audit", "--progress=false"], cwd=repo_root)
    run(["npm", "run", "build", "--prefix", "ui-tui/packages/sentinel-ink"], cwd=repo_root)


def launch_tui(repo_root: Path, dev: bool = True) -> None:
    venv_python = ensure_python_venv(repo_root)
    env = os.environ.copy()
    env.pop("SENTINEL_TUI_DIR", None)
    cmd = [str(venv_python), "sentinel", "--tui"]
    if dev:
        cmd.append("--dev")
    print(f"Launching: {' '.join(cmd)}")
    raise SystemExit(subprocess.call(cmd, cwd=str(repo_root), env=env))


def main() -> int:
    parser = argparse.ArgumentParser(description="Install and launch Sentinel TUI in dev mode.")
    parser.add_argument("--no-launch", action="store_true", help="Install dependencies without launching the TUI")
    parser.add_argument("--skip-python", action="store_true", help="Skip the venv + Python dependency install")
    parser.add_argument("--skip-node", action="store_true", help="Skip Node.js install and TUI npm setup")
    args = parser.parse_args()

    print("Sentinel TUI installer")
    print(f"Repo root: {REPO_ROOT}")

    if not args.skip_python:
        venv_python = ensure_python_venv(REPO_ROOT)
        install_python_project(venv_python)
    else:
        print("Skipped Python setup")

    if not args.skip_node:
        ensure_node()
        install_tui_dependencies(REPO_ROOT)
    else:
        print("Skipped Node/TUI setup")

    print("\nInstallation complete.")
    print("To run manually:")
    print("  python sentinel --tui --dev")

    if not args.no_launch:
        launch_tui(REPO_ROOT, dev=True)

    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        print("\nInterrupted by user.")
        raise SystemExit(130)
    except Exception as exc:  # pragma: no cover
        print(f"\nERROR: {exc}", file=sys.stderr)
        raise SystemExit(1)
