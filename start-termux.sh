#!/data/data/com.termux/files/usr/bin/bash
# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later
# ==============================================================================
# EN: Start SectorTail API and Next.js UI in a single Termux terminal session.
# JA: 単一の Termux ターミナルセッションで API と Next.js UI を起動するスクリプト。
# ==============================================================================
set -euo pipefail
ROOT_DIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"

# EN: Ensure configuration file exists; initialize from .env.example if missing.
# JA: 環境設定ファイルの存在を確認し、未作成の場合は .env.example から初期化する。
python "$ROOT_DIR/scripts/init_env.py" --quiet || true

# EN: Warn if tzdata is missing on Android; fallback timezones are supported but tzdata is ideal.
# JA: Android 上で tzdata が未導入の場合に警告を表示する (内蔵フォールバックがあるため処理は継続)。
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

# EN: Relative data paths resolve against the working directory, so run from the repository root like the
#     other launchers. Keep using backend/ when it already holds a database, so existing data stays visible.
# JA: 相対データパスは作業ディレクトリ基準で解決されるため、他の起動スクリプトと同じくリポジトリルートで
#     起動する。backend/ に既存 DB がある場合は、データが見えなくならないよう backend/ を使い続ける。
BACKEND_CWD="$ROOT_DIR"
if [[ -f "$ROOT_DIR/backend/data/sector_tail.db" ]]; then
  BACKEND_CWD="$ROOT_DIR/backend"
  printf '[SectorTail] warning: using the existing data in backend/ (backend/data/sector_tail.db).\n' >&2
  printf '  start-termux-dev.sh and start-termux-prod.sh use the repository root and do not see this data.\n\n' >&2
fi
( cd "$BACKEND_CWD" && PYTHONPATH="${PYTHONPATH:-$ROOT_DIR:$ROOT_DIR/backend}" exec python "$ROOT_DIR/backend/main.py" ) &
BACKEND_PID=$!
( cd "$ROOT_DIR/frontend" && exec npm run dev ) &
FRONTEND_PID=$!

printf 'SectorTail started in this terminal (backend PID=%s, frontend PID=%s).\n' "$BACKEND_PID" "$FRONTEND_PID"
printf 'Press Ctrl+C to stop both services.\n\n'

# EN: Exit as soon as either service stops; trap handles terminating the companion service.
# JA: いずれかのサービスが停止した時点で終了し、trap により残存サービスもクリーンアップする。
wait -n "$BACKEND_PID" "$FRONTEND_PID"
exit $?
