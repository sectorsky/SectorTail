#!/usr/bin/env bash
# ==============================================================================
# EN: SectorTail production startup launcher and supervisor for Ubuntu / Linux.
# JA: Ubuntu / Linux 向けSectorTail本番起動ランチャーおよびプロセス監視スクリプト。
# ==============================================================================
set -euo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")"
[[ -x .venv/bin/uvicorn ]] || { echo "Run ./setup-ubuntu.sh first." >&2; exit 1; }

# EN: Ensure configuration file exists; initialize from .env.example if missing.
# JA: 環境設定ファイルの存在を確認し、未作成の場合は .env.example から初期化する。
if [[ -x .venv/bin/python ]]; then
  .venv/bin/python scripts/init_env.py --quiet || true
fi

export SECTOR_TAIL_HOME="${SECTOR_TAIL_HOME:-$PWD}"
export HOST="${HOST:-0.0.0.0}"
export PORT="${PORT:-11443}"
export PYTHONPATH="${PYTHONPATH:-$SECTOR_TAIL_HOME:$SECTOR_TAIL_HOME/backend}"
export APP_DEBUG="${APP_DEBUG:-false}"

if [[ -z "${LOG_DIR:-}" && -f .env ]]; then
  LOG_DIR="$(grep -E '^[[:space:]]*LOG_DIR=' .env | tail -n 1 | cut -d= -f2- | tr -d '\r"'\''' || true)"
fi
LOG_DIR="${LOG_DIR:-logs}"
NEXT_LOG_DIR="$LOG_DIR/server"
[[ "$NEXT_LOG_DIR" = /* ]] || NEXT_LOG_DIR="$SECTOR_TAIL_HOME/$NEXT_LOG_DIR"
mkdir -p "$NEXT_LOG_DIR"
export SECTOR_TAIL_NEXT_LOG_FILE="$NEXT_LOG_DIR/nextjs.log"

# EN: Ensure Next.js production build (.next) is generated before starting.
# JA: 起動前に Next.js 本番バンドル (.next) が確実にビルドされていることを保証する。
( cd frontend && NEXT_TELEMETRY_DISABLED=1 NODE_ENV=production npm run build )

# EN: Optional helper to install and enable systemd units when --install-systemd is provided.
# JA: --install-systemd 引数が渡された場合に systemd ユニットとして登録・有効化する。
if [[ "${1:-}" == "--install-systemd" ]]; then
  for unit in deploy/sectortail-backend.service deploy/sectortail-frontend.service; do
    sed -e "s#__SECTOR_TAIL_HOME__#${SECTOR_TAIL_HOME}#g" \
        -e "s#__SECTOR_TAIL_HOST__#${HOST}#g" \
        -e "s#__SECTOR_TAIL_PORT__#${PORT}#g" \
        "$unit" | sudo tee "/etc/systemd/system/$(basename "$unit")" >/dev/null
  done
  sudo systemctl daemon-reload
  sudo systemctl enable --now sectortail-backend.service sectortail-frontend.service
  exit 0
fi

BACKEND_PID=""
FRONTEND_PID=""
STOP_REQUESTED=0

# EN: Recursively terminate a process and all of its spawned children.
# JA: プロセスおよびそのすべての子プロセスツリーを再帰的に停止する。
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
  echo "[SectorTail] Interrupt received. Stopping Backend and Frontend..."
  cleanup_all
  exit 0
}

trap on_signal INT TERM

# EN: Main production supervisor loop supporting seamless restarts upon update/rollback (exit 42).
# JA: アップデート/ロールバック時のシームレスな再起動 (終了コード 42) をサポートする本番監視ループ。
while true; do
  echo "[SectorTail] Starting production Frontend (Next.js)..."
  (
    cd frontend
    export SECTOR_TAIL_NEXT_LOG_REDIRECTED=1
    export NODE_ENV=production
    exec npm run start >> "$SECTOR_TAIL_NEXT_LOG_FILE" 2>&1
  ) &
  FRONTEND_PID=$!
  echo "$FRONTEND_PID" > sectortail-frontend.pid

  echo "[SectorTail] Starting production Backend (Uvicorn on ${HOST}:${PORT})..."
  .venv/bin/uvicorn backend.main:app --host "$HOST" --port "$PORT" --workers 1 &
  BACKEND_PID=$!
  echo "$BACKEND_PID" > sectortail.pid

  set +e
  wait "$BACKEND_PID"
  BACKEND_EXIT=$?
  set -e

  # EN: Stop frontend process whenever backend exits to ensure state synchronization.
  # JA: バックエンド停止時は常にフロントエンドも停止しプロセスの不整合を防止する。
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

  echo "[SectorTail] Backend exited with code ${BACKEND_EXIT}. Shutting down."
  exit "$BACKEND_EXIT"
done
