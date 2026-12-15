@echo off
REM Copyright (C) 2026 SectorSky
REM SPDX-License-Identifier: GPL-3.0-or-later
REM ==============================================================================
REM EN: SectorTail production startup launcher and supervisor loop for Windows.
REM JA: Windows向けSectorTail本番起動ランチャーおよびプロセス監視ループ。
REM ==============================================================================
setlocal EnableExtensions
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
  echo .venv is missing. Run setup-windows.ps1 first.
  exit /b 1
)

REM EN: Ensure environment configuration exists; initialize from template if missing.
REM JA: 環境設定ファイルの存在を確認し、未作成の場合はテンプレートから初期化する。
".venv\Scripts\python.exe" scripts\init_env.py --quiet 2>nul

REM EN: Let startup_supervisor.py honor .env APP_HOST/APP_PORT unless caller explicitly sets HOST/PORT.
REM JA: 呼び出し元での明示的な HOST/PORT 指定が無い限り、startup_supervisor.py 側で .env の APP_HOST/APP_PORT を優先解決する。
if "%LOG_DIR%"=="" set "LOG_DIR=logs"
if "%PYTHONPATH%"=="" set "PYTHONPATH=%CD%;%CD%\backend"
set "APP_DEBUG=false"

if not exist "%LOG_DIR%\server" mkdir "%LOG_DIR%\server"

REM EN: Hand off startup health checks and staged auto-recovery to Python supervisor.
REM JA: 起動時ヘルスチェックおよび段階的自動復旧を Python スーパーバイザーへ委譲する。
".venv\Scripts\python.exe" -u scripts\startup_supervisor.py --ensure-build
exit /b %ERRORLEVEL%
