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

# EN: Read a single KEY=VALUE entry from .env cleanly without mutating the shell if missing.
# JA: .env から指定キーの値を安全に読み取る（未定義時は空文字を返す）。
_read_dotenv_var() {
  local key="$1"
  [[ -f .env ]] || return 0
  grep -E "^[[:space:]]*${key}=" .env | tail -n 1 | cut -d= -f2- | tr -d '\r"'\''' || true
}

# EN: Resolve listen host/port with precedence: caller HOST/PORT > .env APP_HOST/APP_PORT > 0.0.0.0/11443.
# JA: 呼び出し元環境変数 HOST/PORT ＞ .env の APP_HOST/APP_PORT ＞ 既定値 0.0.0.0/11443 の順で解決する。
[[ -n "${HOST:-}" ]] || HOST="$(_read_dotenv_var APP_HOST)"
[[ -n "${PORT:-}" ]] || PORT="$(_read_dotenv_var APP_PORT)"
[[ -n "${LOG_DIR:-}" ]] || LOG_DIR="$(_read_dotenv_var LOG_DIR)"
export HOST="${HOST:-0.0.0.0}" PORT="${PORT:-11443}" PYTHONPATH="${PYTHONPATH:-$PWD:$PWD/backend}" NODE_ENV="development"
LOG_DIR="${LOG_DIR:-logs}"
NEXT_LOG_DIR="$LOG_DIR/server"
[[ "$NEXT_LOG_DIR" = /* ]] || NEXT_LOG_DIR="$PWD/$NEXT_LOG_DIR"
mkdir -p "$NEXT_LOG_DIR"
NEXT_LOG_FILE="$NEXT_LOG_DIR/nextjs.log"

# EN: Prefer launching services in detached tmux sessions when tmux is available.
# JA: tmux が利用可能な場合はバックグラウンドセッションとして起動する。
if command -v tmux >/dev/null; then
  tmux new-session -d -s sectortail-backend "cd '$PWD' && . .venv/bin/activate && PYTHONPATH='$PYTHONPATH' uvicorn backend.main:app --reload --no-proxy-headers --host '$HOST' --port '$PORT'"
  tmux new-session -d -s sectortail-frontend "cd '$PWD/frontend' && APP_PORT='$PORT' SECTOR_TAIL_NEXT_LOG_FILE='$NEXT_LOG_FILE' NODE_ENV=development npm run dev"
  sleep 1
  if ! tmux has-session -t sectortail-backend 2>/dev/null; then
    echo "[WARN] tmux session sectortail-backend exited immediately after launch (check if port $PORT is already in use)." >&2
  fi
  echo "Started tmux sessions sectortail-backend (http://$HOST:$PORT) and sectortail-frontend (Next.js log: $NEXT_LOG_FILE)."
else
  nohup uvicorn backend.main:app --reload --no-proxy-headers --host "$HOST" --port "$PORT" > "$NEXT_LOG_DIR/backend.log" 2>&1 & echo $! > "$NEXT_LOG_DIR/backend.pid"
  ( cd frontend && APP_PORT="$PORT" SECTOR_TAIL_NEXT_LOG_REDIRECTED=1 SECTOR_TAIL_NEXT_LOG_FILE="$NEXT_LOG_FILE" nohup npm run dev >> "$NEXT_LOG_FILE" 2>&1 & echo $! > "$NEXT_LOG_DIR/frontend.pid" )
  echo "tmux is not installed; services started with nohup (backend=http://$HOST:$PORT, logs: $NEXT_LOG_DIR)."
fi
