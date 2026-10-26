#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
[[ -x .venv/bin/uvicorn ]] || { echo "Run ./setup-ubuntu.sh first." >&2; exit 1; }
export SECTOR_TAIL_HOME="${SECTOR_TAIL_HOME:-$PWD}"
export HOST="${HOST:-0.0.0.0}" PORT="${PORT:-11443}"
if [[ -z "${LOG_DIR:-}" && -f .env ]]; then
  LOG_DIR="$(grep -E '^[[:space:]]*LOG_DIR=' .env | tail -n 1 | cut -d= -f2- | tr -d '\r"'\''' || true)"
fi
LOG_DIR="${LOG_DIR:-logs}"
NEXT_LOG_DIR="$LOG_DIR/server"
[[ "$NEXT_LOG_DIR" = /* ]] || NEXT_LOG_DIR="$SECTOR_TAIL_HOME/$NEXT_LOG_DIR"
mkdir -p "$NEXT_LOG_DIR"
export SECTOR_TAIL_NEXT_LOG_FILE="$NEXT_LOG_DIR/nextjs.log"

# [修正] setup-ubuntu.sh は `npm ci` (依存関係インストール) までしか行わず、
#   `npm run build` (本番ビルド) が一度も実行されていなかった。
#   sector-tail-frontend.service は `npm run start` を実行するが、これは
#   事前に `next build` で生成された .next ディレクトリを前提とするため、
#   ビルドなしでは "Could not find a production build" で必ず失敗する。
#   Windows版 (start-windows-prod.bat) と同様に、起動のたびに最新コードで
#   ビルドし直す。
( cd frontend && NODE_ENV=production npm run build )

for unit in deploy/sector-tail-backend.service deploy/sector-tail-frontend.service; do
  sed -e "s#__SECTOR_TAIL_HOME__#${SECTOR_TAIL_HOME}#g" -e "s#__SECTOR_TAIL_HOST__#${HOST}#g" -e "s#__SECTOR_TAIL_PORT__#${PORT}#g" "$unit" | sudo tee "/etc/systemd/system/$(basename "$unit")" >/dev/null
done
sudo systemctl daemon-reload
sudo systemctl enable --now sector-tail-backend.service sector-tail-frontend.service
