#!/usr/bin/env bash
# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later
# ==============================================================================
# EN: Cross-platform POSIX wrapper for SectorTail administrator emergency recovery CLI.
# JA: SectorTail 管理者緊急回復 CLI の POSIX 共通ラッパースクリプト（root 自動権限降格対応）。
# ==============================================================================
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

_need_help="0"
_arg_app_dir=""
_arg_env_file=""
_arg_db_path=""

# EN: Inspect explicit target arguments without shifting $@ so we can preserve target ownership cleanly.
# JA: $@ を保持したまま明示ターゲット引数を解析し、SQLite 所有者へ安全に権限降格できるよう対象パスを特定する。
_args=("$@")
_idx=0
while [[ $_idx -lt ${#_args[@]} ]]; do
  _cur="${_args[$_idx]}"
  case "$_cur" in
    -h|--help)
      _need_help="1"
      ;;
    --app-dir=*)
      _arg_app_dir="${_cur#--app-dir=}"
      ;;
    --app-dir)
      if [[ $((_idx + 1)) -lt ${#_args[@]} ]]; then
        _arg_app_dir="${_args[$((_idx + 1))]}"
        _idx=$((_idx + 1))
      fi
      ;;
    --env-file=*)
      _arg_env_file="${_cur#--env-file=}"
      ;;
    --env-file)
      if [[ $((_idx + 1)) -lt ${#_args[@]} ]]; then
        _arg_env_file="${_args[$((_idx + 1))]}"
        _idx=$((_idx + 1))
      fi
      ;;
    --db-path=*)
      _arg_db_path="${_cur#--db-path=}"
      ;;
    --db-path)
      if [[ $((_idx + 1)) -lt ${#_args[@]} ]]; then
        _arg_db_path="${_args[$((_idx + 1))]}"
        _idx=$((_idx + 1))
      fi
      ;;
  esac
  _idx=$((_idx + 1))
done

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

_determine_owner_probe_path() {
  if [[ -n "$_arg_db_path" ]]; then
    if [[ -e "$_arg_db_path" ]]; then
      printf '%s' "$_arg_db_path"
      return 0
    fi
    local _db_parent
    _db_parent="$(dirname "$_arg_db_path")"
    if [[ -e "$_db_parent" ]]; then
      printf '%s' "$_db_parent"
      return 0
    fi
  fi
  if [[ -n "$_arg_app_dir" ]]; then
    if [[ -e "${_arg_app_dir}/data/sector_tail.db" ]]; then
      printf '%s' "${_arg_app_dir}/data/sector_tail.db"
      return 0
    fi
    if [[ -e "${_arg_app_dir}/data" ]]; then
      printf '%s' "${_arg_app_dir}/data"
      return 0
    fi
    if [[ -e "$_arg_app_dir" ]]; then
      printf '%s' "$_arg_app_dir"
      return 0
    fi
  fi
  if [[ -n "$_arg_env_file" && -e "$_arg_env_file" ]]; then
    local _env_dir
    _env_dir="$(cd "$(dirname "$_arg_env_file")" && pwd)"
    if [[ -e "${_env_dir}/data/sector_tail.db" ]]; then
      printf '%s' "${_env_dir}/data/sector_tail.db"
      return 0
    fi
    printf '%s' "$_env_dir"
    return 0
  fi
  if [[ -e "${SCRIPT_DIR}/data/sector_tail.db" ]]; then
    printf '%s' "${SCRIPT_DIR}/data/sector_tail.db"
    return 0
  fi
  if [[ -e "${SCRIPT_DIR}/data" ]]; then
    printf '%s' "${SCRIPT_DIR}/data"
    return 0
  fi
  printf '%s' "$SCRIPT_DIR"
}

# EN: Drop root privileges to the SQLite/application owner (e.g. sectortail) so WAL/SHM ownership stays intact.
# JA: root 実行時は無限再帰防止ガード付きで DB 所有ユーザー（例: sectortail）へ自動降格し WAL/SHM 所有権を保護する。
if [[ "$_need_help" != "1" ]] \
   && [[ "${EUID:-$(id -u)}" -eq 0 ]] \
   && [[ "${SECTOR_TAIL_RECOVER_PRIV_DROPPED:-0}" != "1" ]]; then
  _probe_path="$(_determine_owner_probe_path)"
  _owner_info="$(_resolve_owner_uid_and_user "$_probe_path" || true)"
  _owner_uid="${_owner_info%%:*}"
  _owner_user="${_owner_info#*:}"
  _current_uid="$(id -u)"
  if [[ -n "$_owner_uid" ]] \
     && [[ "$_owner_uid" != "0" ]] \
     && [[ "$_owner_uid" != "$_current_uid" ]] \
     && [[ -n "$_owner_user" ]] \
     && [[ "$_owner_user" != "UNKNOWN" ]]; then
    if command -v runuser >/dev/null 2>&1; then
      exec runuser -u "$_owner_user" -- env "SECTOR_TAIL_RECOVER_PRIV_DROPPED=1" bash "$SCRIPT_DIR/recover-admin.sh" "$@"
    elif command -v gosu >/dev/null 2>&1; then
      exec gosu "$_owner_user" env "SECTOR_TAIL_RECOVER_PRIV_DROPPED=1" bash "$SCRIPT_DIR/recover-admin.sh" "$@"
    elif command -v sudo >/dev/null 2>&1; then
      exec sudo -u "$_owner_user" env "SECTOR_TAIL_RECOVER_PRIV_DROPPED=1" bash "$SCRIPT_DIR/recover-admin.sh" "$@"
    fi
  fi
fi

# EN: Discover Python interpreter prioritizing the installation's virtualenv without switching CWD.
# JA: 呼び出し元 CWD を変えずに、導入ディレクトリの仮想環境を優先して Python インタプリタを検出する。
if [[ -x "${SCRIPT_DIR}/.venv/bin/python" ]]; then
  PYTHON_BIN="${SCRIPT_DIR}/.venv/bin/python"
elif [[ -x "${SCRIPT_DIR}/backend/.venv/bin/python" ]]; then
  PYTHON_BIN="${SCRIPT_DIR}/backend/.venv/bin/python"
elif command -v python3 >/dev/null 2>&1; then
  PYTHON_BIN="$(command -v python3)"
elif command -v python >/dev/null 2>&1; then
  PYTHON_BIN="$(command -v python)"
else
  echo "[ERROR] Python interpreter not found (.venv/bin/python or python3)." >&2
  exit 1
fi

exec "$PYTHON_BIN" "$SCRIPT_DIR/scripts/recover_admin.py" "$@"
