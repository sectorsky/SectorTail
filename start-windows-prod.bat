@echo off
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

if "%HOST%"=="" set "HOST=0.0.0.0"
if "%PORT%"=="" set "PORT=11443"
if "%LOG_DIR%"=="" set "LOG_DIR=logs"
if "%PYTHONPATH%"=="" set "PYTHONPATH=%CD%;%CD%\backend"
set "APP_DEBUG=false"

if not exist "%LOG_DIR%\server" mkdir "%LOG_DIR%\server"

REM EN: Ensure Next.js production bundle (.next) is generated before running.
REM JA: 実行前に Next.js 本番バンドル (.next) を生成する。
pushd frontend
set "NODE_ENV=production"
set "NEXT_TELEMETRY_DISABLED=1"
call npm run build
if errorlevel 1 (
  popd
  echo [ERROR] Frontend production build failed.
  exit /b 1
)
popd

:supervisor_loop
if exist "sectortail-frontend.pid" del /f /q "sectortail-frontend.pid" >nul 2>nul
if exist "sector-tail-frontend.pid" del /f /q "sector-tail-frontend.pid" >nul 2>nul

echo [SectorTail] Starting production Frontend (Next.js)...
powershell -NoProfile -Command "$p = Start-Process -FilePath 'cmd.exe' -ArgumentList '/c cd /d \"frontend\" && set NODE_ENV=production&& set SECTOR_TAIL_NEXT_LOG_REDIRECTED=1&& npm run start >> \"..\%LOG_DIR%\server\nextjs.log\" 2>&1' -WindowStyle Hidden -PassThru; Set-Content -Path 'sectortail-frontend.pid' -Value $p.Id -NoNewline"

echo [SectorTail] Starting production Backend (Uvicorn on %HOST%:%PORT%)...
".venv\Scripts\python.exe" -m uvicorn backend.main:app --host %HOST% --port %PORT% --workers 1
set "BACKEND_EXIT=%ERRORLEVEL%"

REM EN: Stop running frontend process tree whenever backend exits to preserve state.
REM JA: バックエンド停止時は稼働中のフロントエンドプロセスツリーも確実に停止する。
if exist "sectortail-frontend.pid" (
  for /f "usebackq tokens=*" %%P in ("sectortail-frontend.pid") do (
    taskkill /PID %%P /T /F >nul 2>nul
  )
  del /f /q "sectortail-frontend.pid" >nul 2>nul
)
if exist "sector-tail-frontend.pid" (
  for /f "usebackq tokens=*" %%P in ("sector-tail-frontend.pid") do (
    taskkill /PID %%P /T /F >nul 2>nul
  )
  del /f /q "sector-tail-frontend.pid" >nul 2>nul
)

if "%BACKEND_EXIT%"=="42" (
  echo [SectorTail] Update/Rollback completed ^(exit code 42^). Restarting Backend and Frontend...
  timeout /t 1 /nobreak >nul
  goto supervisor_loop
)

echo [SectorTail] Services stopped ^(exit code %BACKEND_EXIT%^).
exit /b %BACKEND_EXIT%
