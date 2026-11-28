@echo off
REM Copyright (C) 2026 SectorSky
REM SPDX-License-Identifier: GPL-3.0-or-later
REM ==============================================================================
REM EN: SectorTail emergency offline rollback script for Windows.
REM JA: SectorTail 緊急復旧オフラインロールバックスクリプト (Windows)。
REM ==============================================================================
setlocal
cd /d "%~dp0"

REM EN: Discover available Python binary prioritizing local virtual environment.
REM JA: ローカル仮想環境を優先して利用可能な Python バイナリを探索・実行する。
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" "scripts\rollback_update.py" %*
  exit /b %ERRORLEVEL%
)

if exist "backend\.venv\Scripts\python.exe" (
  "backend\.venv\Scripts\python.exe" "scripts\rollback_update.py" %*
  exit /b %ERRORLEVEL%
)

where python >nul 2>nul
if %ERRORLEVEL% EQU 0 (
  python "scripts\rollback_update.py" %*
  exit /b %ERRORLEVEL%
)

where py >nul 2>nul
if %ERRORLEVEL% EQU 0 (
  py -3 "scripts\rollback_update.py" %*
  exit /b %ERRORLEVEL%
)

echo [ERROR] Python interpreter was not found (.venv\Scripts\python.exe or python).
exit /b 1
