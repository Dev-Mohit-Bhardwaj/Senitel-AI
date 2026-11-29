@echo off
setlocal enabledelayedexpansion
cd /d "%~dp0"

echo [SENTINEL AI] Checking Python virtual environment (.venv)...

if not exist ".venv\Scripts\activate.bat" (
    echo [SENTINEL AI] Creating .venv...
    python -m venv .venv --system-site-packages
    if errorlevel 1 (
        echo [ERROR] Python 3.11+ was not found on PATH. Please install Python and try again.
        pause
        exit /b 1
    )
    echo [SENTINEL AI] Installing backend dependencies...
    ".venv\Scripts\python.exe" -m pip install -r backend\requirements.txt
)

if exist ".git" (
    git config core.hooksPath .githooks >nul 2>&1
)

endlocal
call "%~dp0.venv\Scripts\activate.bat"
echo [SENTINEL AI] Virtual environment (.venv) is now ACTIVE.

echo %cmdcmdline% | find /i "/c" >nul
if not errorlevel 1 (
    cmd /k
)
