#!/usr/bin/env bash
# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later
# ==============================================================================
# EN: Idempotent Ubuntu / Linux installer for running SectorTail under a
#     dedicated unprivileged system user and hardened systemd service.
# JA: 専用非特権システムユーザーおよびハードニング済み systemd サービスとして
#     SectorTail を Ubuntu / Linux へ冪等導入・移行・権限修復するインストーラ。
# ==============================================================================
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DEFAULT_INSTALL_DIR="/opt/sectortail"
DEFAULT_SERVICE_USER="sectortail"
DEFAULT_HOST="0.0.0.0"
DEFAULT_BACKEND_PORT="11443"
DEFAULT_FRONTEND_PORT="3000"
CACHE_DIR_NAME="sectortail"
CACHE_DIR="/var/cache/${CACHE_DIR_NAME}"
SYSTEMD_DIR="/etc/systemd/system"
UNIT_NAME="sectortail.service"

INSTALL_DIR="$DEFAULT_INSTALL_DIR"
IN_PLACE="0"
SERVICE_USER="$DEFAULT_SERVICE_USER"
SERVICE_GROUP=""
LISTEN_HOST="$DEFAULT_HOST"
BACKEND_PORT="$DEFAULT_BACKEND_PORT"
FRONTEND_PORT="$DEFAULT_FRONTEND_PORT"
MIGRATE_FROM=""
FIX_PERMISSIONS_ONLY="0"
NO_START="0"
UNINSTALL_MODE="0"
REMOVE_USER="0"

PYTHON_BIN=""
NODE_BIN=""
NPM_BIN=""
declare -a EXTRA_READWRITE_PATHS=()

usage() {
  cat <<'EOF'
SectorTail Ubuntu systemd Service Installer

Usage:
  sudo bash install-ubuntu-service.sh [OPTIONS]

Options:
  --dir <path>             Target installation directory (default: /opt/sectortail)
  --in-place               Configure the current directory instead of syncing files
  --user <name>            Dedicated system user name (default: sectortail)
  --group <name>           Dedicated system group name (default: same as --user)
  --host <ip>              Default backend listen host (default: 0.0.0.0)
  --port <port>            Default backend port 1024-65535 (default: 11443)
  --frontend-port <port>   Default frontend port 1024-65535 (default: 3000)
  --migrate-from <dir>     Safely copy runtime data from an existing directory
  --fix-permissions        Repair ownership and permissions only (non-destructive)
  --no-start               Install and enable unit without starting immediately
  --uninstall              Stop, disable, and remove systemd units and cache
  --remove-user            Remove dedicated user/group (requires --uninstall)
  -h, --help               Show this help message and exit

Exit Codes:
  0  Success
  1  Package install, build, or systemd execution error
  2  Invalid option, privileged port (<1024), ProtectHome path conflict, or non-traversable parent
  3  Unsupported OS, missing root/systemd, or user-home runtime (nvm/pyenv) detected
  4  Migration blocked (active process lock, missing source, or unsafe .env paths)
EOF
}

log_info() {
  printf '[INFO] %s\n' "$*"
}

log_warn() {
  printf '[WARN] %s\n' "$*" >&2
}

fail_with_code() {
  local code="$1"
  shift
  printf '[ERROR] %s\n' "$*" >&2
  exit "$code"
}

canonical_path() {
  local raw="$1"
  if command -v realpath >/dev/null 2>&1; then
    realpath -m "$raw" 2>/dev/null && return 0
  fi
  if command -v python3 >/dev/null 2>&1; then
    python3 -c 'import os, sys; print(os.path.realpath(sys.argv[1]))' "$raw"
    return 0
  fi
  printf '%s\n' "$raw"
}

is_forbidden_home_path() {
  local resolved
  resolved="$(canonical_path "$1")"
  case "$resolved" in
    /home|/home/*|/root|/root/*|/run/user|/run/user/*)
      return 0
      ;;
  esac
  return 1
}

validate_posix_account_name() {
  local value="$1"
  local label="$2"
  if [[ -z "$value" || "$value" == "root" ]]; then
    fail_with_code 2 "Invalid ${label} '${value}'. Dedicated non-root account name is required."
  fi
  if [[ ! "$value" =~ ^[a-z_][a-z0-9_-]{0,31}$ ]]; then
    fail_with_code 2 "Invalid ${label} '${value}'. Must match POSIX identifier ^[a-z_][a-z0-9_-]{0,31}$."
  fi
}

validate_unprivileged_port() {
  local value="$1"
  local label="$2"
  if [[ ! "$value" =~ ^[0-9]+$ ]]; then
    fail_with_code 2 "Invalid ${label} '${value}'. Port must be an integer between 1024 and 65535."
  fi
  local num=$((10#$value))
  if (( num < 1 || num > 65535 )); then
    fail_with_code 2 "Invalid ${label} '${value}'. Port must be within 1-65535."
  fi
  if (( num < 1024 )); then
    fail_with_code 2 "Privileged ${label} '${value}' (<1024) is disallowed under least-privilege hardening. Keep unprivileged ports >=1024 and terminate TLS/80/443 via a reverse proxy (Nginx/Caddy)."
  fi
}

trim_ws() {
  local s="$1"
  s="${s#"${s%%[![:space:]]*}"}"
  s="${s%"${s##*[![:space:]]}"}"
  printf '%s' "$s"
}

strip_env_quotes() {
  local s
  s="$(trim_ws "$1")"
  s="${s%$'\r'}"
  if [[ ${#s} -ge 2 ]]; then
    if [[ "${s:0:1}" == '"' && "${s: -1}" == '"' ]]; then
      s="${s:1:${#s}-2}"
    elif [[ "${s:0:1}" == "'" && "${s: -1}" == "'" ]]; then
      s="${s:1:${#s}-2}"
    fi
  fi
  printf '%s' "$s"
}

append_extra_rw_path() {
  local candidate="$1"
  local base_resolved="$2"
  local resolved
  resolved="$(canonical_path "$candidate")"
  if [[ "$resolved" == "$base_resolved" || "$resolved" == "$base_resolved/"* ]]; then
    return 0
  fi
  local existing
  if [[ ${#EXTRA_READWRITE_PATHS[@]} -gt 0 ]]; then
    for existing in "${EXTRA_READWRITE_PATHS[@]}"; do
      if [[ "$existing" == "$resolved" ]]; then
        return 0
      fi
    done
  fi
  EXTRA_READWRITE_PATHS+=("$resolved")
}

# EN: Validate path-bearing keys in .env against ProtectHome=yes boundaries and collect external ReadWritePaths.
# JA: .env 内のパス指定項目が ProtectHome=yes 境界に抵触しないか検証し、外部書込許可パスを収集する。
validate_env_paths() {
  local env_file="$1"
  local base_dir="$2"
  local reject_base_dir="${3:-}"
  local error_code="${4:-2}"
  EXTRA_READWRITE_PATHS=()

  if [[ ! -f "$env_file" ]]; then
    return 0
  fi

  local base_resolved
  base_resolved="$(canonical_path "$base_dir")"
  local reject_resolved=""
  if [[ -n "$reject_base_dir" ]]; then
    reject_resolved="$(canonical_path "$reject_base_dir")"
  fi

  local line raw_key raw_val key val item resolved is_file_target rw_target
  while IFS= read -r line || [[ -n "$line" ]]; do
    line="$(trim_ws "${line%$'\r'}")"
    [[ -z "$line" || "${line:0:1}" == "#" ]] && continue
    [[ "$line" != *=* ]] && continue
    raw_key="${line%%=*}"
    raw_val="${line#*=}"
    key="$(trim_ws "${raw_key#export }")"
    val="$(strip_env_quotes "$raw_val")"
    [[ -z "$val" ]] && continue

    is_file_target="0"
    local -a candidates=()
    case "$key" in
      SERVERS_DIR|BACKUP_DIR|JAVA_DIR|DATA_DIR|LOG_DIR)
        candidates=("$val")
        ;;
      BACKUP_ALLOWED_LOCAL_ROOTS)
        local normalized_roots="${val//;/,}"
        IFS=',' read -r -a candidates <<<"$normalized_roots"
        ;;
      DATABASE_URL)
        if [[ "$val" == sqlite+aiosqlite:///* ]]; then
          val="${val#sqlite+aiosqlite:///}"
        elif [[ "$val" == sqlite+pysqlite:///* ]]; then
          val="${val#sqlite+pysqlite:///}"
        elif [[ "$val" == sqlite:///* ]]; then
          val="${val#sqlite:///}"
        else
          continue
        fi
        val="${val%%\?*}"
        if [[ -z "$val" || "$val" == ":memory:" || "$val" == file::memory:* ]]; then
          continue
        fi
        is_file_target="1"
        candidates=("$val")
        ;;
      *)
        continue
        ;;
    esac

    for item in "${candidates[@]}"; do
      item="$(trim_ws "$item")"
      [[ -z "$item" ]] && continue
      if [[ "$item" == ~* ]]; then
        printf '[ERROR] %s (%s) resolves inside a home directory (~) blocked by ProtectHome=yes in %s\n' "$key" "$item" "$env_file" >&2
        return "$error_code"
      fi
      if [[ "$item" = /* ]]; then
        resolved="$(canonical_path "$item")"
        if [[ -n "$reject_resolved" ]] && { [[ "$resolved" == "$reject_resolved" ]] || [[ "$resolved" == "$reject_resolved/"* ]]; }; then
          printf '[ERROR] %s (%s) points to migration source %s; update to a relative path or target path before migrating.\n' "$key" "$resolved" "$reject_resolved" >&2
          return "$error_code"
        fi
      else
        resolved="$(canonical_path "$base_resolved/$item")"
      fi

      if is_forbidden_home_path "$resolved"; then
        printf '[ERROR] %s resolves to forbidden path %s inside /home, /root, or /run/user (blocked by ProtectHome=yes).\n' "$key" "$resolved" >&2
        return "$error_code"
      fi

      if [[ "$is_file_target" == "1" ]]; then
        rw_target="$(dirname "$resolved")"
      else
        rw_target="$resolved"
      fi
      append_extra_rw_path "$rw_target" "$base_resolved"
    done
  done <"$env_file"

  return 0
}

run_as_service_user() {
  if command -v runuser >/dev/null 2>&1; then
    runuser -u "$SERVICE_USER" -- "$@"
  else
    sudo -u "$SERVICE_USER" -H "$@"
  fi
}

check_parent_traversal() {
  local target_path="$1"
  local resolved ancestor
  resolved="$(canonical_path "$target_path")"

  local -a parts=()
  local cur="/"
  local rel="${resolved#/}"
  IFS='/' read -r -a parts <<<"$rel"
  local seg
  for seg in "${parts[@]}"; do
    [[ -z "$seg" ]] && continue
    if [[ "$cur" == "/" ]]; then
      cur="/$seg"
    else
      cur="$cur/$seg"
    fi
    if [[ -d "$cur" ]] && [[ "$cur" != "$resolved" ]]; then
      if ! run_as_service_user test -x "$cur"; then
        fail_with_code 2 "Dedicated user '${SERVICE_USER}' cannot traverse parent directory '${cur}' for '${resolved}'. Adjust directory permissions (e.g., chmod o+x '${cur}') or choose /opt/sectortail."
      fi
    fi
  done
}

check_runtime_binary_location() {
  local cmd_name="$1"
  local bin_path="$2"
  local resolved
  resolved="$(readlink -f "$bin_path" 2>/dev/null || canonical_path "$bin_path")"
  if is_forbidden_home_path "$resolved"; then
    fail_with_code 3 "Runtime '${cmd_name}' resolves inside a user home directory (${resolved}; nvm/pyenv/local toolchain), which is inaccessible under ProtectHome=yes and user '${SERVICE_USER}'. Install system-wide Python >=3.11 and Node.js >=20.9.0 via APT/NodeSource into /usr/bin."
  fi
}

validate_existing_runtimes_not_in_home() {
  local cmd path
  for cmd in python3 node npm; do
    if path="$(command -v "$cmd" 2>/dev/null)"; then
      check_runtime_binary_location "$cmd" "$path"
    fi
  done
}

resolve_system_runtimes() {
  local candidate path
  PYTHON_BIN=""
  for candidate in python3.12 python3.11 python3; do
    if path="$(PATH="/usr/local/bin:/usr/bin:/bin:${PATH}" command -v "$candidate" 2>/dev/null)"; then
      check_runtime_binary_location "$candidate" "$path"
      if "$path" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)' 2>/dev/null; then
        PYTHON_BIN="$(readlink -f "$path" 2>/dev/null || canonical_path "$path")"
        break
      fi
    fi
  done
  if [[ -z "$PYTHON_BIN" ]]; then
    fail_with_code 3 "System Python 3.11 or later was not found in system paths (/usr/bin, /usr/local/bin)."
  fi

  NODE_BIN="$(PATH="/usr/local/bin:/usr/bin:/bin:${PATH}" command -v node 2>/dev/null || true)"
  NPM_BIN="$(PATH="/usr/local/bin:/usr/bin:/bin:${PATH}" command -v npm 2>/dev/null || true)"
  if [[ -z "$NODE_BIN" || -z "$NPM_BIN" ]]; then
    fail_with_code 3 "System Node.js / npm was not found in system paths (/usr/bin, /usr/local/bin)."
  fi
  check_runtime_binary_location "node" "$NODE_BIN"
  check_runtime_binary_location "npm" "$NPM_BIN"
  if ! "$NODE_BIN" -e 'const [maj, min] = process.versions.node.split(".").map(Number); process.exit(maj > 20 || (maj === 20 && min >= 9) ? 0 : 1)'; then
    fail_with_code 3 "System Node.js 20.9.0 or later is required (found $("$NODE_BIN" --version 2>&1))."
  fi
}

verify_service_user_can_run_runtimes() {
  local bin
  for bin in "$PYTHON_BIN" "$NODE_BIN" "$NPM_BIN"; do
    if ! run_as_service_user "$bin" --version >/dev/null 2>&1; then
      fail_with_code 3 "Dedicated user '${SERVICE_USER}' cannot execute system runtime '${bin}'."
    fi
  done
}

install_system_packages_if_needed() {
  export DEBIAN_FRONTEND=noninteractive
  apt-get update
  apt-get install -y \
    python3 python3-venv python3-pip python3-dev \
    build-essential libjpeg-dev zlib1g-dev libpng-dev libwebp-dev libfreetype-dev \
    p7zip-full curl ca-certificates rsync

  if ! command -v node >/dev/null 2>&1 || ! node -e 'const [maj, min] = process.versions.node.split(".").map(Number); process.exit(maj > 20 || (maj === 20 && min >= 9) ? 0 : 1)'; then
    if command -v node >/dev/null 2>&1; then
      check_runtime_binary_location "node" "$(command -v node)"
    fi
    log_info "Installing system-wide Node.js 22 LTS via NodeSource..."
    curl -fsSL https://deb.nodesource.com/setup_22.x | bash -
    apt-get install -y nodejs
  fi
}

ensure_service_account() {
  if ! getent group "$SERVICE_GROUP" >/dev/null 2>&1; then
    groupadd --system "$SERVICE_GROUP"
    log_info "Created system group '${SERVICE_GROUP}'."
  fi
  if ! getent passwd "$SERVICE_USER" >/dev/null 2>&1; then
    local nologin_shell="/usr/sbin/nologin"
    if [[ ! -x "$nologin_shell" ]]; then
      nologin_shell="/bin/false"
    fi
    useradd --system --gid "$SERVICE_GROUP" --home-dir "$INSTALL_DIR" --no-create-home --shell "$nologin_shell" "$SERVICE_USER"
    log_info "Created system user '${SERVICE_USER}' (shell: ${nologin_shell})."
  fi
}

prepare_cache_directories() {
  mkdir -p "$CACHE_DIR/pip" "$CACHE_DIR/npm" "$CACHE_DIR/xdg"
  if [[ "${SECTOR_TAIL_SKIP_CHOWN:-0}" != "1" ]]; then
    chown -R "$SERVICE_USER:$SERVICE_GROUP" "$CACHE_DIR"
  fi
  chmod -R u+rwX,g+rX,g-w,o-rwx "$CACHE_DIR"
  chmod 0750 "$CACHE_DIR" "$CACHE_DIR/pip" "$CACHE_DIR/npm" "$CACHE_DIR/xdg"
}

check_no_live_processes_in_dir() {
  local old_dir_resolved
  old_dir_resolved="$(canonical_path "$1")"

  local pid_file pid_val
  for pid_file in \
    "$old_dir_resolved/sectortail.pid" \
    "$old_dir_resolved/sectortail-frontend.pid" \
    "$old_dir_resolved/logs/server/backend.pid" \
    "$old_dir_resolved/logs/server/frontend.pid"
  do
    if [[ -f "$pid_file" ]]; then
      pid_val="$(tr -d '[:space:]' <"$pid_file" || true)"
      if [[ "$pid_val" =~ ^[0-9]+$ ]] && kill -0 "$pid_val" 2>/dev/null; then
        fail_with_code 4 "Active process PID ${pid_val} referenced by ${pid_file}. Stop SectorTail in ${old_dir_resolved} before migrating."
      fi
    fi
  done

  local proc_entry proc_cwd proc_cmd
  for proc_entry in /proc/[0-9]*; do
    [[ -d "$proc_entry" ]] || continue
    [[ "${proc_entry##*/}" == "$$" ]] && continue
    proc_cwd="$(readlink -f "$proc_entry/cwd" 2>/dev/null || true)"
    if [[ "$proc_cwd" == "$old_dir_resolved" || "$proc_cwd" == "$old_dir_resolved/"* ]]; then
      fail_with_code 4 "Active process PID ${proc_entry##*/} has working directory inside ${old_dir_resolved}. Stop all SectorTail and server processes there before migrating."
    fi
    if [[ -r "$proc_entry/cmdline" ]]; then
      proc_cmd="$(tr '\0' ' ' <"$proc_entry/cmdline" 2>/dev/null || true)"
      if [[ "$proc_cmd" == *"$old_dir_resolved"* ]]; then
        fail_with_code 4 "Active process PID ${proc_entry##*/} references ${old_dir_resolved}. Stop all processes using ${old_dir_resolved} before migrating."
      fi
    fi
  done
}

# EN: Safely copy runtime directories/files and WAL-consistent SQLite DB without removing source data.
# JA: 移行元データを削除せずにランタイムディレクトリおよび WAL 整合性のある SQLite DB を安全にコピー移行する。
migrate_runtime_data() {
  local old_dir="$1"
  local target_dir="$2"
  local old_resolved target_resolved
  old_resolved="$(canonical_path "$old_dir")"
  target_resolved="$(canonical_path "$target_dir")"

  if [[ ! -d "$old_resolved" ]]; then
    fail_with_code 4 "Migration source directory does not exist: ${old_resolved}"
  fi
  if [[ "$old_resolved" == "$target_resolved" ]]; then
    fail_with_code 4 "Migration source and target directories are identical: ${old_resolved}"
  fi
  if [[ -f "$old_resolved/.env" ]]; then
    if ! validate_env_paths "$old_resolved/.env" "$target_resolved" "$old_resolved" 4; then
      exit 4
    fi
  fi

  stop_legacy_and_current_units
  check_no_live_processes_in_dir "$old_resolved"

  mkdir -p "$target_resolved"
  local rel_dir
  for rel_dir in data servers backups java_runtimes logs; do
    if [[ -d "$old_resolved/$rel_dir" ]]; then
      mkdir -p "$target_resolved/$rel_dir"
      if command -v rsync >/dev/null 2>&1; then
        rsync -a --exclude='sector_tail.db*' "$old_resolved/$rel_dir/" "$target_resolved/$rel_dir/"
      else
        (
          cd "$old_resolved/$rel_dir" && \
          tar --exclude='./sector_tail.db' --exclude='./sector_tail.db-wal' --exclude='./sector_tail.db-shm' -cf - .
        ) | tar -xf - -C "$target_resolved/$rel_dir"
      fi
    fi
  done

  local env_name
  for env_name in .env .env.local .env.production; do
    if [[ -f "$old_resolved/$env_name" && ! -f "$target_resolved/$env_name" ]]; then
      cp -p "$old_resolved/$env_name" "$target_resolved/$env_name"
    fi
  done

  if [[ -f "$old_resolved/data/sector_tail.db" ]]; then
    mkdir -p "$target_resolved/data"
    rm -f "$target_resolved/data/sector_tail.db-wal" "$target_resolved/data/sector_tail.db-shm"
    local py_exec="${PYTHON_BIN:-python3}"
    "$py_exec" -c '
import sqlite3, sys
src, dst = sys.argv[1], sys.argv[2]
with sqlite3.connect(src) as s_conn, sqlite3.connect(dst) as d_conn:
    s_conn.backup(d_conn)
' "$old_resolved/data/sector_tail.db" "$target_resolved/data/sector_tail.db"
  fi
  log_info "Copied runtime data safely from ${old_resolved} to ${target_resolved} (source preserved)."
}

# EN: Sync application code safely without root-level --delete, preserving user data and binaries.
# JA: ユーザー資産や生成物を消す無差別 --delete を行わずにアプリケーションコードを安全同期する。
sync_application_code() {
  local src_dir="$1"
  local dst_dir="$2"
  local src_resolved dst_resolved
  src_resolved="$(canonical_path "$src_dir")"
  dst_resolved="$(canonical_path "$dst_dir")"

  if [[ "$src_resolved" == "$dst_resolved" ]]; then
    return 0
  fi

  mkdir -p "$dst_resolved"
  if command -v rsync >/dev/null 2>&1; then
    rsync -a \
      --exclude='.git/' \
      --exclude='.venv/' \
      --exclude='venv/' \
      --exclude='backend/.venv/' \
      --exclude='backend/venv/' \
      --exclude='frontend/node_modules/' \
      --exclude='frontend/.next/' \
      --exclude='frontend/tsconfig.tsbuildinfo' \
      --exclude='frontend/public/sw.js' \
      --exclude='frontend/public/sw.js.map' \
      --exclude='node_modules/' \
      --exclude='__pycache__/' \
      --exclude='.pytest_cache/' \
      --exclude='.ruff_cache/' \
      --exclude='.mypy_cache/' \
      --exclude='*.pyc' \
      --exclude='*.pyo' \
      --exclude='*.pid' \
      --exclude='*.log' \
      --exclude='/.env' \
      --exclude='/.env.local' \
      --exclude='/.env.production' \
      --exclude='/servers/' \
      --exclude='/backups/' \
      --exclude='/java_runtimes/' \
      --exclude='/logs/' \
      --exclude='/data/java/' \
      --exclude='/data/tunnels/' \
      --exclude='/data/update_backups/' \
      --exclude='/data/update_staging/' \
      --exclude='/data/initial_admin_password.txt' \
      --exclude='/data/admin_recovery_password.txt' \
      --exclude='/data/RESET_ADMIN_REQUEST' \
      --exclude='/data/sftp_host_key' \
      --exclude='/data/config/executable_allowlist.json' \
      --exclude='/data/*.db*' \
      --exclude='/data/*.sqlite*' \
      "$src_resolved/" "$dst_resolved/"
  else
    (
      cd "$src_resolved" && \
      tar \
        --exclude='./.git' \
        --exclude='./.venv' \
        --exclude='./venv' \
        --exclude='./backend/.venv' \
        --exclude='./backend/venv' \
        --exclude='./frontend/node_modules' \
        --exclude='./frontend/.next' \
        --exclude='./frontend/tsconfig.tsbuildinfo' \
        --exclude='./frontend/public/sw.js' \
        --exclude='./frontend/public/sw.js.map' \
        --exclude='__pycache__' \
        --exclude='.pytest_cache' \
        --exclude='.ruff_cache' \
        --exclude='.mypy_cache' \
        --exclude='*.pyc' \
        --exclude='*.pyo' \
        --exclude='*.pid' \
        --exclude='*.log' \
        --exclude='./.env' \
        --exclude='./.env.local' \
        --exclude='./.env.production' \
        --exclude='./servers' \
        --exclude='./backups' \
        --exclude='./java_runtimes' \
        --exclude='./logs' \
        --exclude='./data/java' \
        --exclude='./data/tunnels' \
        --exclude='./data/update_backups' \
        --exclude='./data/update_staging' \
        --exclude='./data/initial_admin_password.txt' \
        --exclude='./data/admin_recovery_password.txt' \
        --exclude='./data/RESET_ADMIN_REQUEST' \
        --exclude='./data/sftp_host_key' \
        --exclude='./data/config/executable_allowlist.json' \
        --exclude='./data/*.db*' \
        --exclude='./data/*.sqlite*' \
        -cf - .
    ) | tar -xf - -C "$dst_resolved"
  fi

  # EN: Explicitly remove obsolete two-unit templates without using wildcard deletion.
  # JA: 廃止された旧 2 ユニット雛形のみを明示的に削除し、他のファイルを誤削除しない。
  rm -f \
    "$dst_resolved/deploy/sectortail-backend.service" \
    "$dst_resolved/deploy/sectortail-frontend.service"
  log_info "Synchronized application code to ${dst_resolved}."
}

# EN: Apply non-destructive relative permissions that preserve +x on binaries while clamping secrets to 0600.
# JA: 拡張子なし実行バイナリの +x 権限を維持する相対モードで全体を整えた後、秘密ファイルと DB を 0600 に固定する。
apply_workspace_permissions() {
  local target_dir="$1"
  local cache_dir="$2"
  local acct_user="$3"
  local acct_group="$4"

  if [[ "${SECTOR_TAIL_SKIP_CHOWN:-0}" != "1" ]]; then
    chown -R "$acct_user:$acct_group" "$target_dir"
    if [[ -n "$cache_dir" && -d "$cache_dir" ]]; then
      chown -R "$acct_user:$acct_group" "$cache_dir"
    fi
    local ext_rw
    if [[ ${#EXTRA_READWRITE_PATHS[@]} -gt 0 ]]; then
      for ext_rw in "${EXTRA_READWRITE_PATHS[@]}"; do
        if [[ -e "$ext_rw" ]]; then
          chown -R "$acct_user:$acct_group" "$ext_rw"
        fi
      done
    fi
  fi

  chmod -R u+rwX,g+rX,g-w,o-rwx "$target_dir"

  shopt -s nullglob
  local sh_file
  for sh_file in "$target_dir"/*.sh "$target_dir"/deploy/*.sh "$target_dir"/scripts/*.sh; do
    if [[ -f "$sh_file" && ! -L "$sh_file" ]]; then
      chmod u+x,g+x "$sh_file"
    fi
  done
  shopt -u nullglob

  local secret_file
  for secret_file in \
    "$target_dir/.env" \
    "$target_dir/.env.local" \
    "$target_dir/.env.production" \
    "$target_dir/data/initial_admin_password.txt" \
    "$target_dir/data/admin_recovery_password.txt" \
    "$target_dir/data/sftp_host_key"
  do
    if [[ -f "$secret_file" && ! -L "$secret_file" ]]; then
      chmod 0600 "$secret_file"
    fi
  done

  if [[ -d "$target_dir/data" ]]; then
    local db_file
    while IFS= read -r -d '' db_file; do
      chmod 0600 "$db_file"
    done < <(find "$target_dir/data" -maxdepth 1 -type f \( -name '*.db' -o -name '*.db-wal' -o -name '*.db-shm' -o -name '*.sqlite*' \) -print0)
  fi

  if [[ -d "$target_dir/data/tunnels/runtime" ]]; then
    chmod 0700 "$target_dir/data/tunnels/runtime"
    find "$target_dir/data/tunnels/runtime" -type f -exec chmod 0600 {} +
  fi

  if [[ -n "$cache_dir" && -d "$cache_dir" ]]; then
    chmod -R u+rwX,g+rX,g-w,o-rwx "$cache_dir"
    chmod 0750 "$cache_dir"
  fi

  local ext_dir
  if [[ ${#EXTRA_READWRITE_PATHS[@]} -gt 0 ]]; then
    for ext_dir in "${EXTRA_READWRITE_PATHS[@]}"; do
      if [[ -d "$ext_dir" ]]; then
        chmod -R u+rwX,g+rX,g-w,o-rwx "$ext_dir"
        while IFS= read -r -d '' ext_db; do
          chmod 0600 "$ext_db"
        done < <(find "$ext_dir" -maxdepth 2 -type f \( -name '*.db' -o -name '*.db-wal' -o -name '*.db-shm' -o -name '*.sqlite*' \) -print0)
      fi
    done
  fi
}

build_runtimes_as_service_user() {
  local target_dir="$1"
  if [[ ! -x "$target_dir/.venv/bin/python" ]]; then
    run_as_service_user "$PYTHON_BIN" -m venv "$target_dir/.venv"
  fi

  run_as_service_user env \
    HOME="$target_dir" \
    PIP_CACHE_DIR="$CACHE_DIR/pip" \
    XDG_CACHE_HOME="$CACHE_DIR/xdg" \
    PYO3_USE_ABI3_FORWARD_COMPATIBILITY=1 \
    "$target_dir/.venv/bin/python" -m pip install --upgrade pip

  run_as_service_user env \
    HOME="$target_dir" \
    PIP_CACHE_DIR="$CACHE_DIR/pip" \
    XDG_CACHE_HOME="$CACHE_DIR/xdg" \
    PYO3_USE_ABI3_FORWARD_COMPATIBILITY=1 \
    "$target_dir/.venv/bin/python" -m pip install -r "$target_dir/backend/requirements.txt"

  run_as_service_user env \
    -u NODE_ENV \
    -u NPM_CONFIG_PRODUCTION \
    -u NPM_CONFIG_OMIT \
    HOME="$target_dir" \
    NPM_CONFIG_CACHE="$CACHE_DIR/npm" \
    XDG_CACHE_HOME="$CACHE_DIR/xdg" \
    NEXT_TELEMETRY_DISABLED=1 \
    bash -c "cd \"\$1/frontend\" && \"\$2\" ci --include=dev --no-audit --no-fund && \"\$2\" run sync-app-info && NODE_ENV=production \"\$2\" run build" _ "$target_dir" "$NPM_BIN"

  run_as_service_user env \
    HOME="$target_dir" \
    "$target_dir/.venv/bin/python" "$target_dir/scripts/init_env.py" --quiet
}

format_systemd_rw_paths() {
  local out=""
  local p
  for p in "$@"; do
    [[ -z "$p" ]] && continue
    if [[ "$p" == *[[:space:]]* ]]; then
      p="\"$p\""
    fi
    if [[ -z "$out" ]]; then
      out="$p"
    else
      out="${out} ${p}"
    fi
  done
  printf '%s' "$out"
}

# EN: Render systemd unit file while keeping Environment= declarations strictly before EnvironmentFile=.
# JA: Environment= 宣言が必ず EnvironmentFile= より前に並ぶよう保ちつつ systemd ユニットファイルを生成する。
render_systemd_unit() {
  local template_file="$1"
  local output_file="$2"
  local target_dir="$3"
  local acct_user="$4"
  local acct_group="$5"
  local host="$6"
  local be_port="$7"
  local fe_port="$8"
  local cache_dir="$9"
  local cache_name="${10}"

  local rw_paths_str
  rw_paths_str="$(format_systemd_rw_paths "$target_dir" "${EXTRA_READWRITE_PATHS[@]:-}")"

  local tmp_unit
  tmp_unit="$(mktemp)"
  local line
  while IFS= read -r line || [[ -n "$line" ]]; do
    case "$line" in
      User=*)
        printf 'User=%s\n' "$acct_user"
        ;;
      Group=*)
        printf 'Group=%s\n' "$acct_group"
        ;;
      WorkingDirectory=*)
        printf 'WorkingDirectory=%s\n' "$target_dir"
        ;;
      Environment=\"HOME=*)
        printf 'Environment="HOME=%s"\n' "$target_dir"
        ;;
      Environment=\"APP_HOST=*|Environment=\"HOST=*)
        printf 'Environment="APP_HOST=%s"\n' "$host"
        ;;
      Environment=\"APP_PORT=*|Environment=\"PORT=*)
        printf 'Environment="APP_PORT=%s"\n' "$be_port"
        ;;
      Environment=\"FRONTEND_PORT=*)
        printf 'Environment="FRONTEND_PORT=%s"\n' "$fe_port"
        ;;
      Environment=\"PIP_CACHE_DIR=*)
        printf 'Environment="PIP_CACHE_DIR=%s/pip"\n' "$cache_dir"
        ;;
      Environment=\"NPM_CONFIG_CACHE=*)
        printf 'Environment="NPM_CONFIG_CACHE=%s/npm"\n' "$cache_dir"
        ;;
      Environment=\"XDG_CACHE_HOME=*)
        printf 'Environment="XDG_CACHE_HOME=%s/xdg"\n' "$cache_dir"
        ;;
      EnvironmentFile=-*)
        printf 'EnvironmentFile=-%s/.env\n' "$target_dir"
        ;;
      ExecStartPre=*)
        printf 'ExecStartPre=%s/.venv/bin/python %s/scripts/init_env.py --quiet\n' "$target_dir" "$target_dir"
        ;;
      ExecStart=*)
        printf 'ExecStart=%s/.venv/bin/python -u %s/scripts/startup_supervisor.py --ensure-build\n' "$target_dir" "$target_dir"
        ;;
      CacheDirectory=*)
        printf 'CacheDirectory=%s\n' "$cache_name"
        ;;
      ReadWritePaths=*)
        printf 'ReadWritePaths=%s\n' "$rw_paths_str"
        ;;
      *)
        printf '%s\n' "$line"
        ;;
    esac
  done <"$template_file" >"$tmp_unit"

  mv "$tmp_unit" "$output_file"
  chmod 0644 "$output_file"
}

stop_legacy_and_current_units() {
  if ! command -v systemctl >/dev/null 2>&1; then
    return 0
  fi
  local u
  for u in sectortail.service sectortail-backend.service sectortail-frontend.service; do
    if systemctl is-active --quiet "$u" 2>/dev/null; then
      systemctl stop "$u" || true
    fi
  done
}

remove_legacy_two_units() {
  local legacy
  local changed="0"
  for legacy in sectortail-backend.service sectortail-frontend.service; do
    if [[ -e "$SYSTEMD_DIR/$legacy" || -d "$SYSTEMD_DIR/$legacy.d" ]]; then
      systemctl disable --now "$legacy" >/dev/null 2>&1 || true
      rm -rf "$SYSTEMD_DIR/$legacy" "$SYSTEMD_DIR/$legacy.d"
      changed="1"
      log_info "Removed legacy systemd unit ${legacy}."
    fi
  done
  if [[ "$changed" == "1" ]] && command -v systemctl >/dev/null 2>&1; then
    systemctl daemon-reload
  fi
}

perform_uninstall() {
  if command -v systemctl >/dev/null 2>&1; then
    local u
    for u in "$UNIT_NAME" sectortail-backend.service sectortail-frontend.service; do
      systemctl disable --now "$u" >/dev/null 2>&1 || true
    done
  fi

  rm -rf \
    "$SYSTEMD_DIR/$UNIT_NAME" \
    "$SYSTEMD_DIR/$UNIT_NAME.d" \
    "$SYSTEMD_DIR/sectortail-backend.service" \
    "$SYSTEMD_DIR/sectortail-backend.service.d" \
    "$SYSTEMD_DIR/sectortail-frontend.service" \
    "$SYSTEMD_DIR/sectortail-frontend.service.d"
  rm -rf "$CACHE_DIR"

  if command -v systemctl >/dev/null 2>&1; then
    systemctl daemon-reload
    systemctl reset-failed >/dev/null 2>&1 || true
  fi

  log_info "Uninstalled systemd service configuration and cache (${CACHE_DIR})."
  log_info "Application and server data under ${INSTALL_DIR} were preserved."

  if [[ "$REMOVE_USER" == "1" ]]; then
    if getent passwd "$SERVICE_USER" >/dev/null 2>&1; then
      if pgrep -u "$SERVICE_USER" >/dev/null 2>&1; then
        fail_with_code 1 "Cannot remove user '${SERVICE_USER}' while processes owned by it are still running."
      fi
      userdel "$SERVICE_USER"
      log_info "Removed system user '${SERVICE_USER}'."
      log_warn "Any preserved files under ${INSTALL_DIR} may now show a numeric UID owner; adjust with chown before reusing."
    fi
    if getent group "$SERVICE_GROUP" >/dev/null 2>&1; then
      groupdel "$SERVICE_GROUP" >/dev/null 2>&1 || true
    fi
  fi
}

parse_args() {
  while [[ $# -gt 0 ]]; do
    case "$1" in
      --dir)
        [[ $# -ge 2 ]] || fail_with_code 2 "--dir requires a path argument."
        INSTALL_DIR="$2"
        shift 2
        ;;
      --in-place)
        IN_PLACE="1"
        shift
        ;;
      --user)
        [[ $# -ge 2 ]] || fail_with_code 2 "--user requires a user name."
        SERVICE_USER="$2"
        shift 2
        ;;
      --group)
        [[ $# -ge 2 ]] || fail_with_code 2 "--group requires a group name."
        SERVICE_GROUP="$2"
        shift 2
        ;;
      --host)
        [[ $# -ge 2 ]] || fail_with_code 2 "--host requires a bind IP/hostname."
        LISTEN_HOST="$2"
        shift 2
        ;;
      --port)
        [[ $# -ge 2 ]] || fail_with_code 2 "--port requires a port number."
        BACKEND_PORT="$2"
        shift 2
        ;;
      --frontend-port)
        [[ $# -ge 2 ]] || fail_with_code 2 "--frontend-port requires a port number."
        FRONTEND_PORT="$2"
        shift 2
        ;;
      --migrate-from)
        [[ $# -ge 2 ]] || fail_with_code 2 "--migrate-from requires a source directory path."
        MIGRATE_FROM="$2"
        shift 2
        ;;
      --fix-permissions)
        FIX_PERMISSIONS_ONLY="1"
        shift
        ;;
      --no-start)
        NO_START="1"
        shift
        ;;
      --uninstall)
        UNINSTALL_MODE="1"
        shift
        ;;
      --remove-user)
        REMOVE_USER="1"
        shift
        ;;
      -h|--help)
        usage
        exit 0
        ;;
      *)
        fail_with_code 2 "Unknown option: $1 (see --help)"
        ;;
    esac
  done

  if [[ -z "$SERVICE_GROUP" ]]; then
    SERVICE_GROUP="$SERVICE_USER"
  fi
  if [[ "$REMOVE_USER" == "1" && "$UNINSTALL_MODE" != "1" ]]; then
    fail_with_code 2 "--remove-user can only be used together with --uninstall."
  fi
  if [[ "$IN_PLACE" == "1" && "$INSTALL_DIR" == "$DEFAULT_INSTALL_DIR" ]]; then
    INSTALL_DIR="$SCRIPT_DIR"
  fi
  INSTALL_DIR="$(canonical_path "$INSTALL_DIR")"
}

main() {
  parse_args "$@"

  validate_posix_account_name "$SERVICE_USER" "service user"
  validate_posix_account_name "$SERVICE_GROUP" "service group"

  if [[ "$UNINSTALL_MODE" != "1" ]]; then
    validate_unprivileged_port "$BACKEND_PORT" "backend port"
    validate_unprivileged_port "$FRONTEND_PORT" "frontend port"
    if [[ "$BACKEND_PORT" == "$FRONTEND_PORT" ]]; then
      fail_with_code 2 "Backend port (${BACKEND_PORT}) and frontend port (${FRONTEND_PORT}) must differ."
    fi
    if is_forbidden_home_path "$INSTALL_DIR"; then
      fail_with_code 2 "Target directory '${INSTALL_DIR}' is inside /home, /root, or /run/user, which is blocked by systemd ProtectHome=yes. Use a system location such as /opt/sectortail."
    fi
  fi

  if [[ "$(uname -s)" != "Linux" ]]; then
    fail_with_code 3 "install-ubuntu-service.sh supports Linux with systemd only."
  fi
  if [[ "${EUID:-$(id -u)}" -ne 0 ]]; then
    fail_with_code 3 "Root privileges are required. Re-run with sudo: sudo bash $0 $*"
  fi
  if ! command -v systemctl >/dev/null 2>&1; then
    fail_with_code 3 "systemctl command not found; systemd is required."
  fi

  if [[ "$UNINSTALL_MODE" == "1" ]]; then
    perform_uninstall
    exit 0
  fi

  if [[ "$FIX_PERMISSIONS_ONLY" == "1" ]]; then
    [[ -d "$INSTALL_DIR" ]] || fail_with_code 2 "Target directory does not exist for --fix-permissions: ${INSTALL_DIR}"
    ensure_service_account
    check_parent_traversal "$INSTALL_DIR"
    validate_env_paths "$INSTALL_DIR/.env" "$INSTALL_DIR" "" 2
    local ext_dir
    if [[ ${#EXTRA_READWRITE_PATHS[@]} -gt 0 ]]; then
      for ext_dir in "${EXTRA_READWRITE_PATHS[@]}"; do
        check_parent_traversal "$ext_dir"
      done
    fi
    prepare_cache_directories
    apply_workspace_permissions "$INSTALL_DIR" "$CACHE_DIR" "$SERVICE_USER" "$SERVICE_GROUP"
    log_info "Repaired ownership (${SERVICE_USER}:${SERVICE_GROUP}) and permissions under ${INSTALL_DIR}."
    exit 0
  fi

  validate_existing_runtimes_not_in_home

  if [[ -f "$INSTALL_DIR/.env" ]]; then
    validate_env_paths "$INSTALL_DIR/.env" "$INSTALL_DIR" "" 2
  elif [[ -n "$MIGRATE_FROM" && -f "$MIGRATE_FROM/.env" ]]; then
    validate_env_paths "$MIGRATE_FROM/.env" "$INSTALL_DIR" "$MIGRATE_FROM" 4
  fi

  ensure_service_account
  check_parent_traversal "$INSTALL_DIR"

  if [[ -n "$MIGRATE_FROM" ]]; then
    migrate_runtime_data "$MIGRATE_FROM" "$INSTALL_DIR"
  fi

  install_system_packages_if_needed
  resolve_system_runtimes
  verify_service_user_can_run_runtimes
  prepare_cache_directories

  if [[ "$IN_PLACE" != "1" ]]; then
    sync_application_code "$SCRIPT_DIR" "$INSTALL_DIR"
  else
    rm -f \
      "$INSTALL_DIR/deploy/sectortail-backend.service" \
      "$INSTALL_DIR/deploy/sectortail-frontend.service"
  fi

  validate_env_paths "$INSTALL_DIR/.env" "$INSTALL_DIR" "" 2
  local ext_rw
  if [[ ${#EXTRA_READWRITE_PATHS[@]} -gt 0 ]]; then
    for ext_rw in "${EXTRA_READWRITE_PATHS[@]}"; do
      check_parent_traversal "$ext_rw"
    done
  fi

  apply_workspace_permissions "$INSTALL_DIR" "$CACHE_DIR" "$SERVICE_USER" "$SERVICE_GROUP"
  build_runtimes_as_service_user "$INSTALL_DIR"
  apply_workspace_permissions "$INSTALL_DIR" "$CACHE_DIR" "$SERVICE_USER" "$SERVICE_GROUP"

  remove_legacy_two_units

  local template_file="$INSTALL_DIR/deploy/${UNIT_NAME}"
  if [[ ! -f "$template_file" ]]; then
    template_file="$SCRIPT_DIR/deploy/${UNIT_NAME}"
  fi
  [[ -f "$template_file" ]] || fail_with_code 1 "systemd unit template not found: ${template_file}"

  render_systemd_unit \
    "$template_file" \
    "$SYSTEMD_DIR/$UNIT_NAME" \
    "$INSTALL_DIR" \
    "$SERVICE_USER" \
    "$SERVICE_GROUP" \
    "$LISTEN_HOST" \
    "$BACKEND_PORT" \
    "$FRONTEND_PORT" \
    "$CACHE_DIR" \
    "$CACHE_DIR_NAME"

  systemctl daemon-reload
  if [[ "$NO_START" == "1" ]]; then
    systemctl enable "$UNIT_NAME"
    log_info "Installed and enabled ${UNIT_NAME} (--no-start; not started yet)."
  else
    systemctl enable --now "$UNIT_NAME"
    systemctl restart "$UNIT_NAME"
    log_info "Installed, enabled, and started ${UNIT_NAME}."
  fi

  printf '\n========================================================================\n'
  printf 'SectorTail systemd installation complete.\n'
  printf '  Install Root : %s\n' "$INSTALL_DIR"
  printf '  System User  : %s:%s\n' "$SERVICE_USER" "$SERVICE_GROUP"
  printf '  Unit File    : %s/%s\n' "$SYSTEMD_DIR" "$UNIT_NAME"
  printf '  Status Check : sudo systemctl status %s\n' "$UNIT_NAME"
  printf '  Live Logs    : sudo journalctl -u %s -f\n' "$UNIT_NAME"
  printf '  Initial Pass : sudo cat %s/data/initial_admin_password.txt\n' "$INSTALL_DIR"
  printf '========================================================================\n'
}

if [[ "${BASH_SOURCE[0]}" == "$0" ]]; then
  main "$@"
fi
