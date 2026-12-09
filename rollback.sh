#!/usr/bin/env bash
# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later
# ==============================================================================
# EN: SectorTail emergency offline rollback script (Ubuntu / Linux / Termux).
# JA: SectorTail 緊急復旧オフラインロールバックスクリプト (Ubuntu / Linux / Termux)。
# ==============================================================================
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# EN: Detect read-only inspection flags so --help/--list/--dry-run can run safely.
# JA: --help / --list / --dry-run 等の参照系オプション指定時は停止チェックをスキップする。
_rollback_is_readonly="0"
for _arg in "$@"; do
  case "$_arg" in
    -h|--help|--list|--dry-run)
      _rollback_is_readonly="1"
      ;;
  esac
done

# EN: Prevent offline database/code rollback while systemd units are actively running.
# JA: systemd サービス稼働中に DB やコードを上書きして破損させることを防ぐ。
if [[ "$_rollback_is_readonly" != "1" ]] && command -v systemctl >/dev/null 2>&1; then
  for _unit in sectortail.service sectortail-backend.service sectortail-frontend.service; do
    if systemctl is-active --quiet "$_unit" 2>/dev/null; then
      printf '[ERROR] %s is currently active. Stop the service before rolling back:\n' "$_unit" >&2
      printf '  sudo systemctl stop sectortail\n' >&2
      exit 1
    fi
  done
fi

# EN: Drop root privileges to the directory owner (e.g., sectortail) with multi-layer recursion guards.
# JA: root 実行時は無限再帰防止ガード付きでディレクトリ所有者（例: sectortail）へ自動降格して復元ファイル所有権を保つ。
_resolve_owner_uid_and_user() {
  local target="$1"
  local uid=""
  local user=""
  if uid="$(stat -c '%u' "$target" 2>/dev/null)" && user="$(stat -c '%U' "$target" 2>/dev/null)"; then
    printf '%s:%s' "$uid" "$user"
    return 0
  fi
  if uid="$(stat -f '%u' "$target" 2>/dev/null)" && user="$(stat -f '%Su' "$target" 2>/dev/null)"; then
    printf '%s:%s' "$uid" "$user"
    return 0
  fi
  return 1
}

if [[ "$_rollback_is_readonly" != "1" ]] \
   && [[ "${EUID:-$(id -u)}" -eq 0 ]] \
   && [[ "${SECTOR_TAIL_ROLLBACK_PRIV_DROPPED:-0}" != "1" ]]; then
  _owner_info="$(_resolve_owner_uid_and_user "$SCRIPT_DIR" || true)"
  _owner_uid="${_owner_info%%:*}"
  _owner_user="${_owner_info#*:}"
  _current_uid="$(id -u)"
  if [[ -n "$_owner_uid" ]] \
     && [[ "$_owner_uid" != "0" ]] \
     && [[ "$_owner_uid" != "$_current_uid" ]] \
     && [[ -n "$_owner_user" ]] \
     && [[ "$_owner_user" != "UNKNOWN" ]]; then
    _cache_root="${SECTOR_TAIL_CACHE_DIR:-/var/cache/sectortail}"
    declare -a _drop_env=(
      "SECTOR_TAIL_ROLLBACK_PRIV_DROPPED=1"
      "HOME=$SCRIPT_DIR"
    )
    if [[ -d "$_cache_root" ]]; then
      _drop_env+=(
        "PIP_CACHE_DIR=${_cache_root}/pip"
        "NPM_CONFIG_CACHE=${_cache_root}/npm"
        "XDG_CACHE_HOME=${_cache_root}/xdg"
      )
    fi
    if command -v runuser >/dev/null 2>&1; then
      exec runuser -u "$_owner_user" -- env "${_drop_env[@]}" bash "$SCRIPT_DIR/rollback.sh" "$@"
    elif command -v sudo >/dev/null 2>&1; then
      exec sudo -u "$_owner_user" env "${_drop_env[@]}" bash "$SCRIPT_DIR/rollback.sh" "$@"
    fi
  fi
fi

# EN: Discover available Python binary prioritizing local virtual environment.
# JA: ローカル仮想環境を優先して利用可能な Python バイナリを探索・決定する。
if [[ -x ".venv/bin/python" ]]; then
  PYTHON_BIN=".venv/bin/python"
elif [[ -x "backend/.venv/bin/python" ]]; then
  PYTHON_BIN="backend/.venv/bin/python"
elif command -v python3 >/dev/null 2>&1; then
  PYTHON_BIN="$(command -v python3)"
elif command -v python >/dev/null 2>&1; then
  PYTHON_BIN="$(command -v python)"
else
  echo "[ERROR] Python interpreter not found (.venv/bin/python or python3)." >&2
  exit 1
fi

exec "$PYTHON_BIN" "$SCRIPT_DIR/scripts/rollback_update.py" "$@"
