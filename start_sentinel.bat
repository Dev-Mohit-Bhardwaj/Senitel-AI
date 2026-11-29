@echo off
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    call "%~dp0activate_venv.bat"
)

if not exist "frontend\node_modules" (
    echo [SENTINEL AI] Installing frontend dependencies...
    pushd frontend
    call npm install
    popd
)

echo [SENTINEL AI] Launching Backend (port 8000) and Frontend (port 5173)...
start "SENTINEL AI - Backend" cmd /k "cd /d "%~dp0" && call .venv\Scripts\activate.bat && python scripts\run_backend.py"
start "SENTINEL AI - Frontend" cmd /k "cd /d "%~dp0frontend" && npm run dev"
