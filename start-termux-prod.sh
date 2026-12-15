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

# EN: Forward caller HOST/PORT overrides only when set so startup_supervisor.py reads .env APP_HOST/APP_PORT.
# JA: 明示指定された HOST/PORT のみ引き継ぎ、未指定時は startup_supervisor.py に .env の APP_HOST/APP_PORT を解決させる。
[[ -n "${HOST:-}" ]] && export HOST
[[ -n "${PORT:-}" ]] && export PORT
# EN: Scope NODE_ENV=production inside startup_process_ops.py to Next.js subprocesses so updater npm keeps devDependencies.
# JA: 更新時の devDependencies 削除を防ぐため、NODE_ENV=production は startup_process_ops.py 経由で Next.js 子プロセスのみへ付与する。
export PYTHONPATH="${PYTHONPATH:-$PWD:$PWD/backend}"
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
