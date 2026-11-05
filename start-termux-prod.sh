#!/data/data/com.termux/files/usr/bin/bash
# ==============================================================================
# EN: SectorTail production startup launcher and supervisor for Android Termux.
# JA: Android Termux 向けSectorTail本番起動ランチャーおよびプロセス監視スクリプト。
# ==============================================================================
set -euo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")"
# EN: Termux installs packages directly into system Python environment without .venv.
# JA: Termux ではシステム Python へ直接パッケージを導入する構成のため .venv は使用しない。
command -v uvicorn >/dev/null || { echo "Run ./setup-termux.sh first." >&2; exit 1; }

# EN: Ensure configuration file exists; initialize from .env.example if missing.
# JA: 環境設定ファイルの存在を確認し、未作成の場合は .env.example から初期化する。
python scripts/init_env.py --quiet || true

export HOST="${HOST:-0.0.0.0}"
export PORT="${PORT:-11443}"
export PYTHONPATH="${PYTHONPATH:-$PWD:$PWD/backend}"
export NODE_ENV="production"
export APP_DEBUG="${APP_DEBUG:-false}"

if [[ -z "${LOG_DIR:-}" && -f .env ]]; then
  LOG_DIR="$(grep -E '^[[:space:]]*LOG_DIR=' .env | tail -n 1 | cut -d= -f2- | tr -d '\r"'\''' || true)"
fi
LOG_DIR="${LOG_DIR:-logs}"
NEXT_LOG_DIR="$LOG_DIR/server"
[[ "$NEXT_LOG_DIR" = /* ]] || NEXT_LOG_DIR="$PWD/$NEXT_LOG_DIR"
mkdir -p "$NEXT_LOG_DIR"
NEXT_LOG_FILE="$NEXT_LOG_DIR/nextjs.log"

# EN: Ensure Next.js production build (.next) is generated before starting.
# JA: 起動前に Next.js 本番バンドル (.next) が確実にビルドされていることを保証する。
( cd frontend && NEXT_TELEMETRY_DISABLED=1 NODE_ENV=production npm run build )

BACKEND_PID=""
FRONTEND_PID=""
STOP_REQUESTED=0

stop_process_tree() {
  local root_pid="${1:-}"
  [[ -n "$root_pid" ]] || return 0
  if ! kill -0 "$root_pid" 2>/dev/null; then
    return 0
  fi

  local children=""
  if command -v pgrep >/dev/null 2>&1; then
    children="$(pgrep -P "$root_pid" 2>/dev/null || true)"
  fi
  for child in $children; do
    stop_process_tree "$child"
  done

  kill -TERM "$root_pid" 2>/dev/null || true
  for _ in {1..25}; do
    if ! kill -0 "$root_pid" 2>/dev/null; then
      break
    fi
    sleep 0.2
  done
  if kill -0 "$root_pid" 2>/dev/null; then
    kill -KILL "$root_pid" 2>/dev/null || true
  fi
  wait "$root_pid" 2>/dev/null || true
}

cleanup_all() {
  STOP_REQUESTED=1
  stop_process_tree "$BACKEND_PID"
  stop_process_tree "$FRONTEND_PID"
  rm -f sectortail.pid sectortail-frontend.pid sector-tail.pid sector-tail-frontend.pid
}

on_signal() {
  echo ""
  echo "[SectorTail] Interrupt received. Stopping Termux Backend and Frontend..."
  cleanup_all
  exit 0
}

trap on_signal INT TERM

# EN: Termux production supervisor loop supporting seamless restarts upon update/rollback (exit 42).
# JA: アップデート/ロールバック時のシームレスな再起動 (終了コード 42) をサポートする Termux 本番監視ループ。
while true; do
  (
    cd frontend
    export SECTOR_TAIL_NEXT_LOG_REDIRECTED=1
    export SECTOR_TAIL_NEXT_LOG_FILE="$NEXT_LOG_FILE"
    export NODE_ENV=production
    exec npm run start >> "$NEXT_LOG_FILE" 2>&1
  ) &
  FRONTEND_PID=$!
  echo "$FRONTEND_PID" > sectortail-frontend.pid
  echo "SectorTail production frontend started with PID $FRONTEND_PID (log: $NEXT_LOG_FILE)."

  uvicorn backend.main:app --host "$HOST" --port "$PORT" --workers 1 >> sectortail.log 2>&1 &
  BACKEND_PID=$!
  echo "$BACKEND_PID" > sectortail.pid
  echo "SectorTail production backend started with PID $BACKEND_PID."

  set +e
  wait "$BACKEND_PID"
  BACKEND_EXIT=$?
  set -e

  stop_process_tree "$FRONTEND_PID"
  rm -f sectortail.pid sectortail-frontend.pid sector-tail.pid sector-tail-frontend.pid

  if [[ "$STOP_REQUESTED" -eq 1 ]]; then
    exit 0
  fi

  if [[ "$BACKEND_EXIT" -eq 42 ]]; then
    echo "[SectorTail] Update/Rollback restart requested (exit code 42). Restarting Backend and Frontend..."
    sleep 1
    continue
  fi

  echo "[SectorTail] Termux backend exited with code ${BACKEND_EXIT}. Shutting down."
  exit "$BACKEND_EXIT"
done
