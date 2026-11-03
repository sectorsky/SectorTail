#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"

[[ -x .venv/bin/python ]] || { echo "Run ./setup-ubuntu.sh first." >&2; exit 1; }

# 環境設定ファイルの存在を確認・初回初期化
.venv/bin/python scripts/init_env.py --quiet || true

export HOST="${HOST:-0.0.0.0}"
export PORT="${PORT:-11443}"
export PYTHONPATH="${PYTHONPATH:-$PWD:$PWD/backend}"
export NODE_ENV="development"
if [[ -z "${LOG_DIR:-}" && -f .env ]]; then
  LOG_DIR="$(grep -E '^[[:space:]]*LOG_DIR=' .env | tail -n 1 | cut -d= -f2- | tr -d '\r"'\''' || true)"
fi
LOG_DIR="${LOG_DIR:-logs}"
NEXT_LOG_DIR="$LOG_DIR/server"
[[ "$NEXT_LOG_DIR" = /* ]] || NEXT_LOG_DIR="$PWD/$NEXT_LOG_DIR"
mkdir -p "$NEXT_LOG_DIR"
export SECTOR_TAIL_NEXT_LOG_FILE="$NEXT_LOG_DIR/nextjs.log"

VENV_PYTHON="$PWD/.venv/bin/python"

npx concurrently \
  --kill-others \
  --prefix "[{name}]" \
  --names "backend,frontend" \
  --prefix-colors "cyan,green" \
  "\"$VENV_PYTHON\" -m uvicorn backend.main:app --reload --host '$HOST' --port '$PORT'" \
  "cd frontend && npm run dev"
