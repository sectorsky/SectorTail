#!/data/data/com.termux/files/usr/bin/bash
# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later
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

export SECTOR_TAIL_NEXT_LOG_FILE="$NEXT_LOG_DIR/nextjs.log"

# EN: Hand off execution to the Python health check and staged auto-recovery supervisor.
# JA: ヘルスチェックと段階的自動復旧を備えた監視スーパーバイザーへ起動処理を引き渡す。
exec python -u scripts/startup_supervisor.py --ensure-build
