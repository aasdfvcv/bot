# StartBot.ps1
# PowerShell helper to create venv, install requirements and run the bot on Windows.
# Usage (run in PowerShell as administrator if needed):
#   .\StartBot.ps1 -CreateEnv -InstallDeps -Run

param(
    [switch]$CreateEnv,
    [switch]$InstallDeps,
    [switch]$Run
)

$here = Split-Path -Parent $MyInvocation.MyCommand.Definition
Set-Location $here

function Write-Info($s){ Write-Host "[INFO] $s" -ForegroundColor Cyan }
function Write-Err($s){ Write-Host "[ERROR] $s" -ForegroundColor Red }

$venvDir = Join-Path $here 'venv'
$python = "python"

if ($CreateEnv) {
    Write-Info "Creating virtual environment in $venvDir..."
    & $python -m venv $venvDir
    if ($LASTEXITCODE -ne 0) { Write-Err "Failed to create venv"; exit 1 }
    Write-Info "Virtual environment created. Activate with: . $venvDir\Scripts\Activate.ps1"
}

if ($InstallDeps) {
    $pip = Join-Path $venvDir 'Scripts\pip.exe'
    if (-Not (Test-Path $pip)) { Write-Err "pip not found. Activate venv first or run -CreateEnv"; exit 1 }
    Write-Info "Installing dependencies from requirements.txt..."
    & $pip install -r requirements.txt
    if ($LASTEXITCODE -ne 0) { Write-Err "pip install failed"; exit 1 }
    Write-Info "Dependencies installed."
}

if ($Run) {
    # NOTE: This script no longer auto-loads a .env file.
    # Configure bot token and settings by editing `config_data/config.py` or
    # by setting system environment variables before running the script.

    $pythonExe = Join-Path $venvDir 'Scripts\python.exe'
    if (-Not (Test-Path $pythonExe)) { Write-Err "Python executable not found in venv. Activate venv or use -CreateEnv"; exit 1 }

    Write-Info "Starting bot (press Ctrl+C to stop)..."
    & $pythonExe -u bot.py
}

Write-Info "Done."
