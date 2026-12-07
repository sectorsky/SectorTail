#!/data/data/com.termux/files/usr/bin/bash
# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later
# ==============================================================================
# EN: SectorTail development startup launcher for Android Termux.
# JA: Android Termux 向けSectorTail開発サーバー起動ランチャー。
# ==============================================================================
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
command -v uvicorn >/dev/null || { echo "Run ./setup-termux.sh first." >&2; exit 1; }

# EN: Ensure configuration file exists; initialize from .env.example if missing.
# JA: 環境設定ファイルの存在を確認し、未作成の場合は .env.example から初期化する。
python scripts/init_env.py --quiet || true

export HOST="${HOST:-0.0.0.0}" PORT="${PORT:-11443}" PYTHONPATH="${PYTHONPATH:-$PWD:$PWD/backend}" NODE_ENV="development"
if [[ -z "${LOG_DIR:-}" && -f .env ]]; then
  LOG_DIR="$(grep -E '^[[:space:]]*LOG_DIR=' .env | tail -n 1 | cut -d= -f2- | tr -d '\r"'\''' || true)"
fi
LOG_DIR="${LOG_DIR:-logs}"
NEXT_LOG_DIR="$LOG_DIR/server"
[[ "$NEXT_LOG_DIR" = /* ]] || NEXT_LOG_DIR="$PWD/$NEXT_LOG_DIR"
mkdir -p "$NEXT_LOG_DIR"
export SECTOR_TAIL_NEXT_LOG_FILE="$NEXT_LOG_DIR/nextjs.log"

BACKEND_PID=""
FRONTEND_PID=""

cleanup() {
  trap - INT TERM EXIT
  [ -n "$FRONTEND_PID" ] && kill "$FRONTEND_PID" 2>/dev/null || true
  [ -n "$BACKEND_PID" ] && kill "$BACKEND_PID" 2>/dev/null || true
  wait 2>/dev/null || true
}
trap cleanup INT TERM EXIT

uvicorn backend.main:app --reload --no-proxy-headers --host "$HOST" --port "$PORT" &
BACKEND_PID=$!
( cd frontend && exec npm run dev ) &
FRONTEND_PID=$!

printf 'SectorTail dev started (backend PID=%s, frontend PID=%s).\n' "$BACKEND_PID" "$FRONTEND_PID"
printf 'Press Ctrl+C to stop both services.\n\n'

wait -n "$BACKEND_PID" "$FRONTEND_PID"
exit $?
