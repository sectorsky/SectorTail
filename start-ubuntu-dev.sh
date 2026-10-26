#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
[[ -x .venv/bin/uvicorn ]] || { echo "Run ./setup-ubuntu.sh first." >&2; exit 1; }
. .venv/bin/activate
export HOST="${HOST:-0.0.0.0}" PORT="${PORT:-11443}" PYTHONPATH="${PYTHONPATH:-$PWD:$PWD/backend}" NODE_ENV="development"
if [[ -z "${LOG_DIR:-}" && -f .env ]]; then
  LOG_DIR="$(grep -E '^[[:space:]]*LOG_DIR=' .env | tail -n 1 | cut -d= -f2- | tr -d '\r"'\''' || true)"
fi
LOG_DIR="${LOG_DIR:-logs}"
NEXT_LOG_DIR="$LOG_DIR/server"
[[ "$NEXT_LOG_DIR" = /* ]] || NEXT_LOG_DIR="$PWD/$NEXT_LOG_DIR"
mkdir -p "$NEXT_LOG_DIR"
NEXT_LOG_FILE="$NEXT_LOG_DIR/nextjs.log"
if command -v tmux >/dev/null; then
  tmux new-session -d -s sector-tail-backend "cd '$PWD' && . .venv/bin/activate && PYTHONPATH='$PYTHONPATH' uvicorn backend.main:app --reload --host '$HOST' --port '$PORT'"
  tmux new-session -d -s sector-tail-frontend "cd '$PWD/frontend' && SECTOR_TAIL_NEXT_LOG_FILE='$NEXT_LOG_FILE' NODE_ENV=development npm run dev"
  echo "Started tmux sessions sector-tail-backend and sector-tail-frontend (Next.js log: $NEXT_LOG_FILE)."
else
  nohup uvicorn backend.main:app --reload --host "$HOST" --port "$PORT" > /tmp/sector-tail-backend.log 2>&1 & echo $! > /tmp/sector-tail-backend.pid
  ( cd frontend && SECTOR_TAIL_NEXT_LOG_REDIRECTED=1 SECTOR_TAIL_NEXT_LOG_FILE="$NEXT_LOG_FILE" nohup npm run dev >> "$NEXT_LOG_FILE" 2>&1 & echo $! > /tmp/sector-tail-frontend.pid )
  echo "tmux is not installed; services started with nohup (Next.js log: $NEXT_LOG_FILE)."
fi
