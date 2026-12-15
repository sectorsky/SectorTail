#!/usr/bin/env bash
# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later
# ==============================================================================
# EN: SectorTail development startup launcher using concurrently for unified terminal logs.
# JA: concurrently を用いて単一ターミナルでログを統合表示する開発起動ランチャー。
# ==============================================================================
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"

[[ -x .venv/bin/python ]] || { echo "Run ./setup-ubuntu.sh first." >&2; exit 1; }

# EN: Ensure configuration file exists; initialize from .env.example if missing.
# JA: 環境設定ファイルの存在を確認し、未作成の場合は .env.example から初期化する。
.venv/bin/python scripts/init_env.py --quiet || true

# EN: Read a single KEY=VALUE entry from .env cleanly when caller overrides are unset.
# JA: 環境変数が未指定の場合に .env から対象設定値を読み取る。
_read_dotenv_var() {
  local key="$1"
  [[ -f .env ]] || return 0
  grep -E "^[[:space:]]*${key}=" .env | tail -n 1 | cut -d= -f2- | tr -d '\r"'\''' || true
}

[[ -n "${HOST:-}" ]] || HOST="$(_read_dotenv_var APP_HOST)"
[[ -n "${PORT:-}" ]] || PORT="$(_read_dotenv_var APP_PORT)"
[[ -n "${LOG_DIR:-}" ]] || LOG_DIR="$(_read_dotenv_var LOG_DIR)"
export HOST="${HOST:-0.0.0.0}"
export PORT="${PORT:-11443}"
export APP_PORT="${PORT}"
export PYTHONPATH="${PYTHONPATH:-$PWD:$PWD/backend}"
export NODE_ENV="development"
LOG_DIR="${LOG_DIR:-logs}"
NEXT_LOG_DIR="$LOG_DIR/server"
[[ "$NEXT_LOG_DIR" = /* ]] || NEXT_LOG_DIR="$PWD/$NEXT_LOG_DIR"
mkdir -p "$NEXT_LOG_DIR"
export SECTOR_TAIL_NEXT_LOG_FILE="$NEXT_LOG_DIR/nextjs.log"

VENV_PYTHON="$PWD/.venv/bin/python"

# EN: Concurrently stream both backend and frontend logs to standard output.
# JA: バックエンドとフロントエンドのログを標準出力に統合ストリーミングする。
npx concurrently \
  --kill-others \
  --prefix "[{name}]" \
  --names "backend,frontend" \
  --prefix-colors "cyan,green" \
  "\"$VENV_PYTHON\" -m uvicorn backend.main:app --reload --no-proxy-headers --host '$HOST' --port '$PORT'" \
  "cd frontend && npm run dev"
