@echo off
setlocal

cd /d "%~dp0"

echo Starting Retirement Calculator local app...

if not exist ".venv\Scripts\python.exe" (
  echo Creating local Python virtual environment...
  py -3 -m venv .venv
)

echo Installing Python dependencies...
".venv\Scripts\python.exe" -m pip install -e .
if errorlevel 1 goto :error

if not exist "frontend\node_modules" (
  echo Installing frontend dependencies...
  pushd frontend
  npm install --package-lock=false
  popd
  if errorlevel 1 goto :error
)

echo Checking Ollama local inference service...
curl -s http://localhost:11434/api/tags >nul 2>nul
if errorlevel 1 (
  echo Ollama was not reachable at http://localhost:11434.
  echo The app will still run, but local LLM budget parsing will be unavailable.
) else (
  echo Ollama is reachable.
)

echo Starting backend on http://127.0.0.1:8000
start "Retirement Calculator API" cmd /k ".venv\Scripts\python.exe -m uvicorn api.main:app --host 127.0.0.1 --port 8000"

echo Starting frontend on http://127.0.0.1:5173
start "Retirement Calculator UI" cmd /k "cd /d %~dp0frontend && npm run dev"

timeout /t 3 >nul
start http://127.0.0.1:5173

echo Retirement Calculator is starting in your browser.
exit /b 0

:error
echo Startup failed. Review the error output above.
pause
exit /b 1
