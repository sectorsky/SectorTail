# ==============================================================================
# EN: SectorTail environment bootstrap script for Windows PowerShell.
# JA: Windows PowerShell 向けSectorTail環境セットアップスクリプト。
# ==============================================================================
$ErrorActionPreference = 'Stop'
$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $ProjectRoot

# EN: Function to ensure a command is available and meets minimum required major version.
# JA: 指定コマンドが存在し、要求される最小メジャーバージョンを満たしていることを検証する関数。
function Require-Version([string]$Command, [int]$MinimumMajor, [string]$Name) {
  if (-not (Get-Command $Command -ErrorAction SilentlyContinue)) { throw "$Name is required but was not found in PATH." }
  $raw = (& $Command --version 2>&1 | Select-Object -First 1)
  if ($raw -notmatch '(\d+)') { throw "Could not determine $Name version." }
  if ([int]$Matches[1] -lt $MinimumMajor) { throw "$Name $MinimumMajor or newer is required (detected: $raw)." }
}

Require-Version 'python' 3 'Python'
& python -c "import sys; raise SystemExit(0 if sys.version_info >= (3,11) else 1)"
if ($LASTEXITCODE -ne 0) { throw 'Python 3.11 or newer is required.' }
Require-Version 'node' 18 'Node.js'
if (-not (Get-Command npm -ErrorAction SilentlyContinue)) { throw 'npm is required but was not found in PATH.' }

# EN: Set up Python virtual environment and install backend/frontend dependencies.
# JA: Python 仮想環境を作成し、バックエンドおよびフロントエンド依存パッケージを導入する。
if (-not (Test-Path '.venv\Scripts\python.exe')) { python -m venv .venv }
& .\.venv\Scripts\python.exe -m pip install --upgrade pip
& .\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
Push-Location frontend
npm ci
Pop-Location

# EN: Initialize .env configuration file on first setup with secure random SECRET_KEY.
# JA: 初回セットアップ時に安全な SECRET_KEY を自動生成して .env を作成する (既存 .env は保護)。
& .\.venv\Scripts\python.exe scripts\init_env.py

Write-Host 'Setup complete. Use start-windows-dev.bat or start-windows-prod.bat.'
