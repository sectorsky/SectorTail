@echo off
REM Copyright (C) 2026 SectorSky
REM SPDX-License-Identifier: GPL-3.0-or-later
REM ==============================================================================
REM EN: Windows wrapper script for SectorTail administrator emergency recovery CLI.
REM JA: Windows 用 SectorTail 管理者緊急回復 CLI ラッパースクリプト。
REM ==============================================================================
setlocal
set "SCRIPT_DIR=%~dp0"

if exist "%SCRIPT_DIR%.venv\Scripts\python.exe" (
  "%SCRIPT_DIR%.venv\Scripts\python.exe" "%SCRIPT_DIR%scripts\recover_admin.py" %*
  exit /b %ERRORLEVEL%
)

if exist "%SCRIPT_DIR%backend\.venv\Scripts\python.exe" (
  "%SCRIPT_DIR%backend\.venv\Scripts\python.exe" "%SCRIPT_DIR%scripts\recover_admin.py" %*
  exit /b %ERRORLEVEL%
)

where python >nul 2>nul
if %ERRORLEVEL% EQU 0 (
  python "%SCRIPT_DIR%scripts\recover_admin.py" %*
  exit /b %ERRORLEVEL%
)

where py >nul 2>nul
if %ERRORLEVEL% EQU 0 (
  py -3 "%SCRIPT_DIR%scripts\recover_admin.py" %*
  exit /b %ERRORLEVEL%
)

echo [ERROR] Python interpreter was not found (.venv\Scripts\python.exe or python).
exit /b 1
