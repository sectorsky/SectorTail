@echo off
REM SectorTail Emergency Offline Rollback Script (Windows)
setlocal
cd /d "%~dp0"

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
