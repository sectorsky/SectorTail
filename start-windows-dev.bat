@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\activate.bat" (
  echo .venv is missing. Run setup-windows.ps1 first.
  exit /b 1
)

REM 環境設定ファイルの存在を確認・初回初期化
call ".venv\Scripts\python.exe" scripts\init_env.py --quiet 2>nul

if "%HOST%"=="" set "HOST=0.0.0.0"
if "%PORT%"=="" set "PORT=11443"
if "%LOG_DIR%"=="" set "LOG_DIR=logs"
if "%PYTHONPATH%"=="" set "PYTHONPATH=%CD%;%CD%\backend"
if not exist "%LOG_DIR%\server" mkdir "%LOG_DIR%\server"
call ".venv\Scripts\activate.bat"
start "SectorTail Backend (dev)" cmd /k "set PYTHONPATH=%PYTHONPATH%&& uvicorn backend.main:app --reload --host %HOST% --port %PORT%"
start "SectorTail Frontend (dev)" /D "%CD%\frontend" cmd /k "set NODE_ENV=development&& npm run dev"
echo SectorTail development services started (Next.js log: %LOG_DIR%\server\nextjs.log).
