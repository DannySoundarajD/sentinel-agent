@echo off
setlocal
cd /d "%~dp0"
set "SENTINEL_TUI_DIR="
".venv\Scripts\python.exe" sentinel --tui --dev
