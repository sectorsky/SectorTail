@echo off
REM Copyright (C) 2026 SectorSky
REM SPDX-License-Identifier: GPL-3.0-or-later
REM ==============================================================================
REM EN: SectorTail development startup launcher for Windows command prompt.
REM JA: Windowsコマンドプロンプト向けSectorTail開発サーバー起動スクリプト。
REM ==============================================================================
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\activate.bat" (
  echo .venv is missing. Run setup-windows.ps1 first.
  exit /b 1
)

REM EN: Ensure environment configuration exists; initialize from template if missing.
REM JA: 環境設定ファイルの存在を確認し、未作成の場合はテンプレートから初期化する。
call ".venv\Scripts\python.exe" scripts\init_env.py --quiet 2>nul

set "ENV_APP_HOST="
set "ENV_APP_PORT="
set "ENV_LOG_DIR="
if exist ".env" (
  for /f "usebackq eol=# tokens=1,* delims==" %%A in (".env") do (
    if /i "%%~A"=="APP_HOST" set "ENV_APP_HOST=%%~B"
    if /i "%%~A"=="APP_PORT" set "ENV_APP_PORT=%%~B"
    if /i "%%~A"=="LOG_DIR" set "ENV_LOG_DIR=%%~B"
  )
)
if "%HOST%"=="" set "HOST=%ENV_APP_HOST%"
if "%HOST%"=="" set "HOST=0.0.0.0"
if "%PORT%"=="" set "PORT=%ENV_APP_PORT%"
if "%PORT%"=="" set "PORT=11443"
if "%LOG_DIR%"=="" set "LOG_DIR=%ENV_LOG_DIR%"
if "%LOG_DIR%"=="" set "LOG_DIR=logs"
if "%PYTHONPATH%"=="" set "PYTHONPATH=%CD%;%CD%\backend"
if not exist "%LOG_DIR%\server" mkdir "%LOG_DIR%\server"
call ".venv\Scripts\activate.bat"

REM EN: Launch backend API and frontend Next.js dev server in separate console windows.
REM JA: バックエンドAPIおよびフロントエンド開発サーバーを別ウィンドウで起動する。
start "SectorTail Backend (dev)" cmd /k "set PYTHONPATH=%PYTHONPATH%&& uvicorn backend.main:app --reload --no-proxy-headers --host %HOST% --port %PORT%"
start "SectorTail Frontend (dev)" /D "%CD%\frontend" cmd /k "set APP_PORT=%PORT%&& set NODE_ENV=development&& npm run dev"
echo SectorTail development services started (Next.js log: %LOG_DIR%\server\nextjs.log).
