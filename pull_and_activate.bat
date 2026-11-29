@echo off
cd /d "%~dp0"

echo [SENTINEL AI] Pulling latest changes from GitHub...
git pull
if errorlevel 1 (
    echo [ERROR] git pull failed. Please resolve any git issues and retry.
    pause
    exit /b 1
)

call "%~dp0activate_venv.bat"
