#!/usr/bin/env bash
# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later
# ==============================================================================
# EN: SectorTail development startup launcher for Ubuntu (tmux or background nohup).
# JA: Ubuntu向けSectorTail開発サーバー起動ランチャー (tmux または nohup 運用)。
# ==============================================================================
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
[[ -x .venv/bin/uvicorn ]] || { echo "Run ./setup-ubuntu.sh first." >&2; exit 1; }
. .venv/bin/activate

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
NEXT_LOG_FILE="$NEXT_LOG_DIR/nextjs.log"

# EN: Prefer launching services in detached tmux sessions when tmux is available.
# JA: tmux が利用可能な場合はバックグラウンドセッションとして起動する。
if command -v tmux >/dev/null; then
  tmux new-session -d -s sectortail-backend "cd '$PWD' && . .venv/bin/activate && PYTHONPATH='$PYTHONPATH' uvicorn backend.main:app --reload --no-proxy-headers --host '$HOST' --port '$PORT'"
  tmux new-session -d -s sectortail-frontend "cd '$PWD/frontend' && SECTOR_TAIL_NEXT_LOG_FILE='$NEXT_LOG_FILE' NODE_ENV=development npm run dev"
  echo "Started tmux sessions sectortail-backend and sectortail-frontend (Next.js log: $NEXT_LOG_FILE)."
else
  nohup uvicorn backend.main:app --reload --no-proxy-headers --host "$HOST" --port "$PORT" > "$NEXT_LOG_DIR/backend.log" 2>&1 & echo $! > "$NEXT_LOG_DIR/backend.pid"
  ( cd frontend && SECTOR_TAIL_NEXT_LOG_REDIRECTED=1 SECTOR_TAIL_NEXT_LOG_FILE="$NEXT_LOG_FILE" nohup npm run dev >> "$NEXT_LOG_FILE" 2>&1 & echo $! > "$NEXT_LOG_DIR/frontend.pid" )
  echo "tmux is not installed; services started with nohup (logs: $NEXT_LOG_DIR)."
fi
