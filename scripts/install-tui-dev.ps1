param(
    [string]$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path,
    [switch]$SkipPythonSetup,
    [switch]$SkipNodeSetup,
    [switch]$NoLaunch
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

function Write-Section {
    param([string]$Message)
    Write-Host ""
    Write-Host "========================================" -ForegroundColor Cyan
    Write-Host $Message -ForegroundColor Cyan
    Write-Host "========================================" -ForegroundColor Cyan
}

function Invoke-Checked {
    param(
        [Parameter(Mandatory = $true)][string]$FilePath,
        [Parameter(Mandatory = $true)][string[]]$Arguments,
        [Parameter(Mandatory = $true)][string]$Description
    )

    Write-Host "Running: $FilePath $($Arguments -join ' ')" -ForegroundColor DarkGray
    & $FilePath @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "$Description failed with exit code $LASTEXITCODE."
    }
}

$repoRoot = (Resolve-Path $RepoRoot).Path
Set-Location $repoRoot

$venvPath = Join-Path $repoRoot ".venv"
$launcherPath = Join-Path $repoRoot "sentinel-tui-dev.cmd"

Write-Section "Preparing Sentinel TUI dev environment"
Write-Host "Repo root: $repoRoot"

if (-not $SkipPythonSetup) {
    Write-Section "Python environment"
    $pythonCmd = Get-Command py -ErrorAction SilentlyContinue
    if (-not $pythonCmd) {
        throw "Python is not installed or not on PATH. Install Python 3.11+ and re-run this installer."
    }

    if (-not (Test-Path $venvPath)) {
        Write-Host "Creating .venv ..."
        Invoke-Checked -FilePath "py" -Arguments @("-3", "-m", "venv", ".venv") -Description "Create virtual environment"
    }

    $venvPython = if (Test-Path (Join-Path $venvPath "Scripts\python.exe")) {
        Join-Path $venvPath "Scripts\python.exe"
    } else {
        Join-Path $venvPath "bin\python"
    }

    if (-not (Test-Path $venvPython)) {
        throw "Virtual environment Python was not created at $venvPython"
    }

    Write-Host "Installing Python dependencies for dev mode ..."
    Invoke-Checked -FilePath $venvPython -Arguments @("-m", "pip", "install", "--upgrade", "pip", "setuptools", "wheel") -Description "Upgrade pip tooling"
    Invoke-Checked -FilePath $venvPython -Arguments @("-m", "pip", "install", "-e", ".[dev]") -Description "Install project dependencies"
}

if (-not $SkipNodeSetup) {
    Write-Section "Node.js toolchain"
    $nodeCmd = Get-Command node -ErrorAction SilentlyContinue
    if (-not $nodeCmd) {
        $winget = Get-Command winget -ErrorAction SilentlyContinue
        if (-not $winget) {
            throw "Node.js is not installed and winget was not found. Install Node.js 22+ manually, then re-run this script."
        }

        Write-Host "Installing Node.js LTS via winget ..."
        & winget install --id OpenJS.NodeJS.LTS --accept-source-agreements --accept-package-agreements --silent
        if ($LASTEXITCODE -ne 0) {
            throw "Node.js installation via winget failed."
        }
        $env:Path = [System.Environment]::GetEnvironmentVariable("Path", "Machine") + ";" + [System.Environment]::GetEnvironmentVariable("Path", "User")
    }

    $nodeVersion = (& node -v 2>$null)
    if (-not $nodeVersion) {
        throw "Node.js is still not available on PATH after installation."
    }

    $major = [int]($nodeVersion.TrimStart("v").Split(".")[0])
    if ($major -lt 22) {
        throw "Node.js $nodeVersion is installed, but Sentinel TUI requires Node.js 22 or newer. Upgrade Node.js and re-run this installer."
    }

    Write-Host "Node.js version: $nodeVersion"

    Write-Host "Installing TUI workspace dependencies ..."
    Invoke-Checked -FilePath "npm" -Arguments @("install", "--workspace", "ui-tui", "--include=dev", "--silent", "--no-fund", "--no-audit", "--progress=false") -Description "Install TUI frontend dependencies"

    Write-Host "Building Sentinel Ink package for dev mode ..."
    Invoke-Checked -FilePath "npm" -Arguments @("run", "build", "--prefix", "ui-tui/packages/sentinel-ink") -Description "Build Ink package"
}

Write-Section "Create launcher"
$cmdContent = @"
@echo off
setlocal
cd /d "%~dp0"
set "SENTINEL_TUI_DIR="
".venv\Scripts\python.exe" sentinel --tui --dev
"@
Set-Content -Path $launcherPath -Value $cmdContent -Encoding ASCII
Write-Host "Launcher created: $launcherPath"
Write-Host "You can run it with: $launcherPath"
Write-Host "Or directly: .\.venv\Scripts\python.exe sentinel --tui --dev"

if (-not $NoLaunch) {
    Write-Section "Launching TUI in dev mode"
    & (Join-Path $repoRoot ".venv\Scripts\python.exe") "sentinel" "--tui" "--dev"
}
