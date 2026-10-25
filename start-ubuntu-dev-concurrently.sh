#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"

[[ -x .venv/bin/python ]] || { echo "Run ./setup-ubuntu.sh first." >&2; exit 1; }

export HOST="${HOST:-0.0.0.0}"
export PORT="${PORT:-11443}"
export PYTHONPATH="${PYTHONPATH:-$PWD:$PWD/backend}"
export NODE_ENV="development"

VENV_PYTHON="$PWD/.venv/bin/python"

npx concurrently \
  --kill-others \
  --prefix "[{name}]" \
  --names "backend,frontend" \
  --prefix-colors "cyan,green" \
  "\"$VENV_PYTHON\" -m uvicorn backend.main:app --reload --host '$HOST' --port '$PORT'" \
  "cd frontend && npm run dev"
