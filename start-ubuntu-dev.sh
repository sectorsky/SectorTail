#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
[[ -x .venv/bin/uvicorn ]] || { echo "Run ./setup-ubuntu.sh first." >&2; exit 1; }
. .venv/bin/activate
export HOST="${HOST:-0.0.0.0}" PORT="${PORT:-11443}" PYTHONPATH="${PYTHONPATH:-$PWD:$PWD/backend}" NODE_ENV="development"
if command -v tmux >/dev/null; then
  tmux new-session -d -s sector-tail-backend "cd '$PWD' && . .venv/bin/activate && PYTHONPATH='$PYTHONPATH' uvicorn backend.main:app --reload --host '$HOST' --port '$PORT'"
  tmux new-session -d -s sector-tail-frontend "cd '$PWD/frontend' && NODE_ENV=development npm run dev"
  echo 'Started tmux sessions sector-tail-backend and sector-tail-frontend.'
else
  nohup uvicorn backend.main:app --reload --host "$HOST" --port "$PORT" > /tmp/sector-tail-backend.log 2>&1 & echo $! > /tmp/sector-tail-backend.pid
  ( cd frontend && nohup npm run dev > /tmp/sector-tail-frontend.log 2>&1 & echo $! > /tmp/sector-tail-frontend.pid )
  echo 'tmux is not installed; services started with nohup.'
fi
