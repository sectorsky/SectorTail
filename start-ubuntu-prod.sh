#!/usr/bin/env bash
# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later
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

# EN: Optional helper to install and enable systemd units when --install-systemd is provided.
# JA: --install-systemd 引数が渡された場合に systemd ユニットとして登録・有効化する。
if [[ "${1:-}" == "--install-systemd" ]]; then
  ( cd frontend && NEXT_TELEMETRY_DISABLED=1 NODE_ENV=production npm run build )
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

# EN: Hand off execution to the Python health check and staged auto-recovery supervisor.
# JA: ヘルスチェックと段階的自動復旧を備えた監視スーパーバイザーへ起動処理を引き渡す。
exec .venv/bin/python -u scripts/startup_supervisor.py --ensure-build
