#!/usr/bin/env bash
# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later
# ==============================================================================
# EN: SectorTail production startup launcher and supervisor for Ubuntu / Linux.
# JA: Ubuntu / Linux 向けSectorTail本番起動ランチャーおよびプロセス監視スクリプト。
# ==============================================================================
set -euo pipefail

# EN: Compute arguments passed to install-ubuntu-service.sh; never pass --in-place under ProtectHome paths.
# JA: install-ubuntu-service.sh への委譲引数を決定する（ProtectHome 境界配下では --in-place を渡さない）。
build_systemd_delegate_args() {
  local src_dir="$1"
  case "$src_dir" in
    /home|/home/*|/root|/root/*|/run/user|/run/user/*)
      return 0
      ;;
    *)
      printf '%s\n' "--dir" "$src_dir" "--in-place"
      return 0
      ;;
  esac
}

main() {
  local script_dir
  script_dir="$(readlink -f "$(dirname "${BASH_SOURCE[0]}")" 2>/dev/null || (cd "$(dirname "${BASH_SOURCE[0]}")" && pwd))"
  cd "$script_dir"

  # EN: Delegate --install-systemd to install-ubuntu-service.sh before checking local .venv,
  #     avoiding --in-place when invoked under /home, /root, or /run/user (ProtectHome=yes).
  # JA: ProtectHome=yes との衝突を防ぐため /home・/root・/run/user 配下からの実行時は
  #     --in-place を使わず既定の /opt/sectortail 導入として install-ubuntu-service.sh へ委譲する。
  if [[ "${1:-}" == "--install-systemd" ]]; then
    shift
    local installer="$script_dir/install-ubuntu-service.sh"
    [[ -f "$installer" ]] || { echo "Installer script not found: $installer" >&2; exit 1; }
    local -a delegate_args=()
    mapfile -t delegate_args < <(build_systemd_delegate_args "$script_dir")
    if [[ ${#delegate_args[@]} -eq 0 ]]; then
      printf '[INFO] Source directory (%s) is inside a user home path blocked by systemd ProtectHome=yes.\n' "$script_dir"
      printf '[INFO] Delegating installation to /opt/sectortail (pass --dir /srv/sectortail etc. to override).\n'
    fi
    if [[ "${EUID:-$(id -u)}" -ne 0 ]]; then
      exec sudo bash "$installer" "${delegate_args[@]}" "$@"
    fi
    exec bash "$installer" "${delegate_args[@]}" "$@"
  fi

  [[ -x .venv/bin/uvicorn ]] || { echo "Run ./setup-ubuntu.sh first." >&2; exit 1; }

  # EN: Ensure configuration file exists; initialize from .env.example if missing.
  # JA: 環境設定ファイルの存在を確認し、未作成の場合は .env.example から初期化する。
  if [[ -x .venv/bin/python ]]; then
    .venv/bin/python scripts/init_env.py --quiet || true
  fi

  export SECTOR_TAIL_HOME="${SECTOR_TAIL_HOME:-$PWD}"
  # EN: Preserve explicit caller HOST/PORT overrides without shadowing .env APP_HOST/APP_PORT defaults.
  # JA: 呼び出し元からの明示的な HOST/PORT 指定のみを透過し、未指定時は .env の APP_HOST/APP_PORT を優先させる。
  [[ -n "${HOST:-}" ]] && export HOST
  [[ -n "${PORT:-}" ]] && export PORT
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

  # EN: Hand off execution to the Python health check and staged auto-recovery supervisor.
  # JA: ヘルスチェックと段階的自動復旧を備えた監視スーパーバイザーへ起動処理を引き渡す。
  exec .venv/bin/python -u scripts/startup_supervisor.py --ensure-build
}

if [[ "${BASH_SOURCE[0]}" == "$0" ]]; then
  main "$@"
fi
