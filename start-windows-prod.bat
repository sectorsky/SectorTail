@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\activate.bat" (
  echo .venv is missing. Run setup-windows.ps1 first.
  exit /b 1
)
if "%HOST%"=="" set "HOST=0.0.0.0"
if "%PORT%"=="" set "PORT=11443"
if "%LOG_DIR%"=="" set "LOG_DIR=logs"
if "%PYTHONPATH%"=="" set "PYTHONPATH=%CD%;%CD%\backend"
if not exist "%LOG_DIR%\server" mkdir "%LOG_DIR%\server"
call ".venv\Scripts\activate.bat"
start "SectorTail Backend (prod)" cmd /k "set PYTHONPATH=%PYTHONPATH%&& set APP_DEBUG=false&& uvicorn backend.main:app --host %HOST% --port %PORT% --workers 1"
pushd frontend
set NODE_ENV=production
call npm run build
call npm run start
popd
