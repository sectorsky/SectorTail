# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later
# ==============================================================================
# EN: SectorTail environment bootstrap script for Windows PowerShell.
# JA: Windows PowerShell 向けSectorTail環境セットアップスクリプト。
# ==============================================================================
$ErrorActionPreference = 'Stop'
$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $ProjectRoot

# EN: Function to ensure a command is available and meets minimum required major/minor version.
# JA: 指定コマンドが存在し、要求される最小メジャー・マイナーバージョンを満たしていることを検証する関数。
function Require-Version([string]$Command, [int]$MinimumMajor, [string]$Name, [int]$MinimumMinor = 0) {
  if (-not (Get-Command $Command -ErrorAction SilentlyContinue)) { throw "$Name is required but was not found in PATH." }
  $raw = (& $Command --version 2>&1 | Select-Object -First 1)
  if ($raw -notmatch '(\d+)(?:\.(\d+))?') { throw "Could not determine $Name version." }
  $maj = [int]$Matches[1]
  $min = if ($Matches[2]) { [int]$Matches[2] } else { 0 }
  if (($maj -lt $MinimumMajor) -or ($maj -eq $MinimumMajor -and $min -lt $MinimumMinor)) {
    if ($MinimumMinor -gt 0) {
      throw "$Name $MinimumMajor.$MinimumMinor.0 or newer is required (detected: $raw)."
    }
    throw "$Name $MinimumMajor or newer is required (detected: $raw)."
  }
}

Require-Version 'python' 3 'Python'
& python -c "import sys; raise SystemExit(0 if sys.version_info >= (3,11) else 1)"
if ($LASTEXITCODE -ne 0) { throw 'Python 3.11 or newer is required.' }
Require-Version 'node' 20 'Node.js' 9
if (-not (Get-Command npm -ErrorAction SilentlyContinue)) { throw 'npm is required but was not found in PATH.' }

# EN: Set up Python virtual environment and install backend/frontend dependencies.
# JA: Python 仮想環境を作成し、バックエンドおよびフロントエンド依存パッケージを導入する。
if (-not (Test-Path '.venv\Scripts\python.exe')) { python -m venv .venv }
& .\.venv\Scripts\python.exe -m pip install --upgrade pip
& .\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
# EN: Install frontend packages with strict lockfile fidelity and isolated cache retry on NTFS lock/cacache contention.
# JA: ロックファイル厳守の npm ci と、NTFS ロック・cacache 競合発生時の隔離キャッシュ再試行により依存関係を構築する。
Push-Location frontend
$prevNodeEnv = $env:NODE_ENV
$prevNpmProd = $env:NPM_CONFIG_PRODUCTION
$prevNpmOmit = $env:NPM_CONFIG_OMIT
Remove-Item Env:NODE_ENV -ErrorAction SilentlyContinue
Remove-Item Env:NPM_CONFIG_PRODUCTION -ErrorAction SilentlyContinue
Remove-Item Env:NPM_CONFIG_OMIT -ErrorAction SilentlyContinue
try {
  & npm ci --maxsockets=4 --include=dev --no-audit --no-fund
  if ($LASTEXITCODE -ne 0) {
    $emptyDir = Join-Path ([System.IO.Path]::GetTempPath()) ("sectortail-empty-" + [System.Guid]::NewGuid().ToString('N'))
    $fallbackCache = Join-Path ([System.IO.Path]::GetTempPath()) ("sectortail-npm-cache-" + [System.Guid]::NewGuid().ToString('N'))
    try {
      if (Test-Path -LiteralPath 'node_modules') {
        New-Item -ItemType Directory -Force -Path $emptyDir | Out-Null
        robocopy "$emptyDir" "node_modules" /MIR /NFL /NDL /NJH /NJS /NC /NS /NP | Out-Null
        $global:LASTEXITCODE = 0
        Remove-Item -LiteralPath 'node_modules' -Recurse -Force -ErrorAction SilentlyContinue
      }
      New-Item -ItemType Directory -Force -Path $fallbackCache | Out-Null
      & npm ci --cache "$fallbackCache" --maxsockets=4 --include=dev --no-audit --no-fund
      if ($LASTEXITCODE -ne 0) {
        throw "npm ci failed with exit code $LASTEXITCODE"
      }
    } finally {
      Remove-Item -LiteralPath $emptyDir -Recurse -Force -ErrorAction SilentlyContinue
      Remove-Item -LiteralPath $fallbackCache -Recurse -Force -ErrorAction SilentlyContinue
    }
  }
} finally {
  if ($null -ne $prevNodeEnv) { $env:NODE_ENV = $prevNodeEnv } else { Remove-Item Env:NODE_ENV -ErrorAction SilentlyContinue }
  if ($null -ne $prevNpmProd) { $env:NPM_CONFIG_PRODUCTION = $prevNpmProd } else { Remove-Item Env:NPM_CONFIG_PRODUCTION -ErrorAction SilentlyContinue }
  if ($null -ne $prevNpmOmit) { $env:NPM_CONFIG_OMIT = $prevNpmOmit } else { Remove-Item Env:NPM_CONFIG_OMIT -ErrorAction SilentlyContinue }
  Pop-Location
}

# EN: Initialize .env configuration file on first setup with secure random SECRET_KEY.
# JA: 初回セットアップ時に安全な SECRET_KEY を自動生成して .env を作成する (既存 .env は保護)。
& .\.venv\Scripts\python.exe scripts\init_env.py

Write-Host 'Setup complete. Use start-windows-dev.bat or start-windows-prod.bat.'
