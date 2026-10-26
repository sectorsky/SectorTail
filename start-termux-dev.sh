#!/data/data/com.termux/files/usr/bin/bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
# [修正] Termux は venv 運用をやめ、システムPythonへ直接 pip install する
#   従来方式に戻したため、.venv の存在チェック/activate は行わない。
#   uvicorn はシステムPythonの site-packages にインストールされている前提。
command -v uvicorn >/dev/null || { echo "Run ./setup-termux.sh first." >&2; exit 1; }
export HOST="${HOST:-0.0.0.0}" PORT="${PORT:-11443}" PYTHONPATH="${PYTHONPATH:-$PWD:$PWD/backend}" NODE_ENV="development"
if [[ -z "${LOG_DIR:-}" && -f .env ]]; then
  LOG_DIR="$(grep -E '^[[:space:]]*LOG_DIR=' .env | tail -n 1 | cut -d= -f2- | tr -d '\r"'\''' || true)"
fi
LOG_DIR="${LOG_DIR:-logs}"
NEXT_LOG_DIR="$LOG_DIR/server"
[[ "$NEXT_LOG_DIR" = /* ]] || NEXT_LOG_DIR="$PWD/$NEXT_LOG_DIR"
mkdir -p "$NEXT_LOG_DIR"
export SECTOR_TAIL_NEXT_LOG_FILE="$NEXT_LOG_DIR/nextjs.log"

# [修正] このスクリプトは元々 backend (uvicorn) しか起動しておらず、
#   frontend (Next.js, port 3000) が一切立ち上がっていなかったため
#   localhost:3000 にアクセス拒否されていた。旧 start-termux.sh の
#   frontend+backend 同時起動 + Ctrl+C で両方終了する trap パターンを踏襲する。
BACKEND_PID=""
FRONTEND_PID=""

cleanup() {
  trap - INT TERM EXIT
  [ -n "$FRONTEND_PID" ] && kill "$FRONTEND_PID" 2>/dev/null || true
  [ -n "$BACKEND_PID" ] && kill "$BACKEND_PID" 2>/dev/null || true
  wait 2>/dev/null || true
}
trap cleanup INT TERM EXIT

uvicorn backend.main:app --reload --host "$HOST" --port "$PORT" &
BACKEND_PID=$!
( cd frontend && exec npm run dev ) &
FRONTEND_PID=$!

printf 'SectorTail dev started (backend PID=%s, frontend PID=%s).\n' "$BACKEND_PID" "$FRONTEND_PID"
printf 'Press Ctrl+C to stop both services.\n\n'

# どちらかが停止したら trap が残りも終了させる。
wait -n "$BACKEND_PID" "$FRONTEND_PID"
exit $?
