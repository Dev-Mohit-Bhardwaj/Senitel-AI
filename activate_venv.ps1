# SENTINEL AI PowerShell environment setup and activation
$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $ProjectRoot

if (-not (Test-Path ".venv\Scripts\Activate.ps1")) {
    Write-Host "[SENTINEL AI] Creating .venv..." -ForegroundColor Cyan
    python -m venv .venv --system-site-packages
    if ($LASTEXITCODE -ne 0) {
        Write-Error "Python 3.11+ is required on PATH."
        exit 1
    }
    Write-Host "[SENTINEL AI] Installing backend dependencies..." -ForegroundColor Cyan
    & ".\.venv\Scripts\python.exe" -m pip install -r backend\requirements.txt
}

if (Test-Path ".git") {
    git config core.hooksPath .githooks 2>$null
}

. ".\.venv\Scripts\Activate.ps1"
Write-Host "[SENTINEL AI] Virtual environment (.venv) is now ACTIVE." -ForegroundColor Green
