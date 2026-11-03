#!/data/data/com.termux/files/usr/bin/bash
# Start the Python API and Next.js UI in one Termux session.
set -euo pipefail
ROOT_DIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"

# 環境設定ファイルの存在を確認・初回初期化
python "$ROOT_DIR/scripts/init_env.py" --quiet || true

# tzdata 未導入のまま起動した場合の事前警告
#   コード側に pytz/UTC フォールバックがあるため起動は失敗しないが、
#   tzdata が入っていれば zoneinfo が直接解決できて最も確実なので、
#   未導入時だけ一度だけ注意を表示する (処理は止めない)。
if ! python -c "import tzdata" 2>/dev/null; then
  printf '[SectorTail] note: python package "tzdata" is not installed.\n' >&2
  printf '  It is recommended to run ./setup-termux.sh (or: pip install tzdata).\n' >&2
  printf '  The app will still start via the built-in fallback.\n\n' >&2
fi
BACKEND_PID=""
FRONTEND_PID=""

cleanup() {
  trap - INT TERM EXIT
  [ -n "$FRONTEND_PID" ] && kill "$FRONTEND_PID" 2>/dev/null || true
  [ -n "$BACKEND_PID" ] && kill "$BACKEND_PID" 2>/dev/null || true
  wait 2>/dev/null || true
}
trap cleanup INT TERM EXIT

if [[ -z "${LOG_DIR:-}" && -f "$ROOT_DIR/.env" ]]; then
  LOG_DIR="$(grep -E '^[[:space:]]*LOG_DIR=' "$ROOT_DIR/.env" | tail -n 1 | cut -d= -f2- | tr -d '\r"'\''' || true)"
fi
LOG_DIR="${LOG_DIR:-logs}"
NEXT_LOG_DIR="$LOG_DIR/server"
[[ "$NEXT_LOG_DIR" = /* ]] || NEXT_LOG_DIR="$ROOT_DIR/$NEXT_LOG_DIR"
mkdir -p "$NEXT_LOG_DIR"
export SECTOR_TAIL_NEXT_LOG_FILE="$NEXT_LOG_DIR/nextjs.log"

( cd "$ROOT_DIR/backend" && exec python main.py ) &
BACKEND_PID=$!
( cd "$ROOT_DIR/frontend" && exec npm run dev ) &
FRONTEND_PID=$!

printf 'SectorTail started in this terminal (backend PID=%s, frontend PID=%s).\n' "$BACKEND_PID" "$FRONTEND_PID"
printf 'Press Ctrl+C to stop both services.\n\n'

# Exit as soon as either service stops; the trap terminates the remaining one.
wait -n "$BACKEND_PID" "$FRONTEND_PID"
exit $?
