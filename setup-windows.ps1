$ErrorActionPreference = 'Stop'
$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $ProjectRoot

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

if (-not (Test-Path '.venv\Scripts\python.exe')) { python -m venv .venv }
& .\.venv\Scripts\python.exe -m pip install --upgrade pip
& .\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
Push-Location frontend
npm ci
Pop-Location

if (-not (Test-Path '.env')) { Copy-Item .env.example .env }
$envText = Get-Content .env -Raw
# [修正] .env.example のプレースホルダーは
#   "change-me-to-a-random-secret-key-at-least-32-chars" であり、
#   従来の比較対象 "sector-tail-secret-key-please-change-in-production"
#   (config.py 側のPythonハードコードのデフォルト値) とは異なる文字列だった。
#   一致しない正規表現のため、このランダム生成が一度も実行されず、
#   .env.example のプレースホルダーがそのまま本番のSECRET_KEYとして
#   残ってしまう欠陥があった。
if ($envText -match '(?m)^SECRET_KEY=change-me-to-a-random-secret-key-at-least-32-chars\s*$') {
  $secret = -join ((1..64) | ForEach-Object { '{0:x2}' -f (Get-Random -Maximum 256) })
  $envText = $envText -replace '(?m)^SECRET_KEY=.*$', "SECRET_KEY=$secret"
  Set-Content .env $envText -NoNewline
}
Write-Host 'Setup complete. Use start-windows-dev.bat or start-windows-prod.bat.'
