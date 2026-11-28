#!/usr/bin/env bash
# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later
# ==============================================================================
# EN: Docker container entrypoint synchronizing bundled data defaults, runtime env, and permissions.
# JA: 同梱デフォルトデータ・初回 SECRET_KEY (.env)・実行権限を安全に初期化する Docker エントリーポイント。
# ==============================================================================
set -euo pipefail

APP_DIR="${SECTOR_TAIL_HOME:-/app}"
DEFAULTS_DIR="${SECTOR_TAIL_DEFAULTS_DIR:-/opt/sectortail-defaults/data}"

# EN: Resolve Python binary preferring the container virtualenv with system fallback.
# JA: コンテナ内の Python 仮想環境を優先解決し、未存在時はシステム python3 へフォールバックする。
if [ -n "${SECTOR_TAIL_PYTHON:-}" ] && [ -x "${SECTOR_TAIL_PYTHON}" ]; then
  PYTHON_BIN="${SECTOR_TAIL_PYTHON}"
elif [ -x "$APP_DIR/.venv/bin/python" ]; then
  PYTHON_BIN="$APP_DIR/.venv/bin/python"
elif command -v python3 >/dev/null 2>&1; then
  PYTHON_BIN="$(command -v python3)"
else
  PYTHON_BIN="$(command -v python)"
fi

# EN: Support optional PUID/PGID permission alignment only when container starts as root, then drop to sectortail.
# JA: root 起動時のみ PUID/PGID に合わせた所有権調整を行い、直ちに非特権ユーザー sectortail へ権限降格する。
if [ "$(id -u)" -eq 0 ]; then
  TARGET_UID="${PUID:-1000}"
  TARGET_GID="${PGID:-1000}"

  if ! echo "$TARGET_UID" | grep -Eq '^[0-9]+$' || ! echo "$TARGET_GID" | grep -Eq '^[0-9]+$'; then
    echo "[entrypoint] ERROR: PUID and PGID must be numeric (got PUID='${TARGET_UID}', PGID='${TARGET_GID}')." >&2
    exit 1
  fi

  CUR_GID="$(id -g sectortail)"
  CUR_UID="$(id -u sectortail)"
  if [ "$CUR_GID" != "$TARGET_GID" ]; then
    groupmod -o -g "$TARGET_GID" sectortail
  fi
  if [ "$CUR_UID" != "$TARGET_UID" ]; then
    usermod -o -u "$TARGET_UID" sectortail
  fi

  mkdir -p "$APP_DIR/data" "$APP_DIR/servers" "$APP_DIR/backups" "$APP_DIR/logs" "$APP_DIR/java_runtimes"
  chown -R sectortail:sectortail "$APP_DIR/data" "$APP_DIR/logs"
  # EN: Align top-level mount roots without recursively walking huge world directories unless ownership differs.
  # JA: 巨大なワールドデータ配下の不要な走査を避けつつ、バインドマウントのトップディレクトリ所有権を整える。
  for mount_dir in "$APP_DIR/servers" "$APP_DIR/backups" "$APP_DIR/java_runtimes"; do
    chown sectortail:sectortail "$mount_dir" || true
  done

  exec gosu sectortail "$0" "$@"
fi

# EN: Ensure required runtime directories exist inside mounted volumes.
# JA: マウントされたボリューム配下に必須のランタイムディレクトリを作成する。
mkdir -p \
  "$APP_DIR/data" \
  "$APP_DIR/data/lang" \
  "$APP_DIR/data/license" \
  "$APP_DIR/data/config" \
  "$APP_DIR/servers" \
  "$APP_DIR/backups" \
  "$APP_DIR/logs/app" \
  "$APP_DIR/logs/server" \
  "$APP_DIR/java_runtimes"

if [ ! -w "$APP_DIR/data" ]; then
  echo "[entrypoint] ERROR: '$APP_DIR/data' is not writable by uid=$(id -u) gid=$(id -g)." >&2
  echo "[entrypoint] Run 'chown -R 1000:1000 ./data ./servers ./backups ./logs ./java_runtimes' on the host or set PUID/PGID with root startup." >&2
  exit 1
fi

# EN: Refresh immutable bundled system data assets when DEFAULTS_DIR is available without touching user data or custom languages.
# JA: ユーザーデータやカスタム言語を保護しつつ、標準同梱メタデータ・ライセンス・標準言語ファイルを常に同期する。
if [ -d "$DEFAULTS_DIR" ]; then
  if [ -f "$DEFAULTS_DIR/app-info.json" ]; then
    cp -f "$DEFAULTS_DIR/app-info.json" "$APP_DIR/data/app-info.json"
  fi
  for lang_file in en_US.json ja_JP.json; do
    if [ -f "$DEFAULTS_DIR/lang/$lang_file" ]; then
      cp -f "$DEFAULTS_DIR/lang/$lang_file" "$APP_DIR/data/lang/$lang_file"
    fi
  done
  for lic_file in node-licenses.json python-licenses.json; do
    if [ -f "$DEFAULTS_DIR/license/$lic_file" ]; then
      cp -f "$DEFAULTS_DIR/license/$lic_file" "$APP_DIR/data/license/$lic_file"
    fi
  done
  if [ -f "$DEFAULTS_DIR/config/executable_allowlist.default.json" ]; then
    cp -f "$DEFAULTS_DIR/config/executable_allowlist.default.json" "$APP_DIR/data/config/executable_allowlist.default.json"
  fi
fi

# EN: Persist auto-generated SECRET_KEY inside /app/data/.env across container recreations unless supplied externally.
# JA: 外部から強固な SECRET_KEY が与えられるか .env が存在する場合は維持し、未設定時は永続ボリューム /app/data/.env へ自動生成する。
is_weak_or_placeholder_secret() {
  local val="${1:-}"
  case "$val" in
    ""|"change-me-to-a-random-secret-key-at-least-32-chars"|"sectortail-secret-key-please-change-in-production"|"sector-tail-secret-key-please-change-in-production")
      return 0
      ;;
  esac
  if [ "${#val}" -lt 32 ]; then
    return 0
  fi
  return 1
}

if [ -f "$APP_DIR/.env" ]; then
  :
elif [ -f "$APP_DIR/data/.env" ]; then
  ln -sfn "$APP_DIR/data/.env" "$APP_DIR/.env"
elif is_weak_or_placeholder_secret "${SECRET_KEY:-}" && [ -f "$APP_DIR/.env.example" ]; then
  "$PYTHON_BIN" - "$APP_DIR/.env.example" "$APP_DIR/data/.env" <<'PYEOF'
import os
import re
import secrets
import sys
from pathlib import Path

src = Path(sys.argv[1]).read_text(encoding="utf-8-sig")
new_secret = secrets.token_urlsafe(48)
updated, count = re.subn(
    r"^SECRET_KEY=.*$",
    f"SECRET_KEY={new_secret}",
    src,
    count=1,
    flags=re.MULTILINE,
)
if count == 0:
    updated = src.rstrip() + f"\nSECRET_KEY={new_secret}\n"

dst = Path(sys.argv[2])
dst.parent.mkdir(parents=True, exist_ok=True)
fd = os.open(dst, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
with os.fdopen(fd, "w", encoding="utf-8") as fp:
    fp.write(updated)
os.chmod(dst, 0o600)
PYEOF
  ln -sfn "$APP_DIR/data/.env" "$APP_DIR/.env"
  echo "[entrypoint] Initialized persistent $APP_DIR/data/.env with a generated SECRET_KEY."
fi

export SECTOR_TAIL_HOME="$APP_DIR"
export SECTOR_TAIL_CONTAINER="${SECTOR_TAIL_CONTAINER:-1}"
export APP_HOST="${APP_HOST:-0.0.0.0}"
export APP_PORT="${APP_PORT:-11443}"
export HOST="${HOST:-$APP_HOST}"
export PORT="${PORT:-$APP_PORT}"
export FRONTEND_HOST="${FRONTEND_HOST:-0.0.0.0}"
export FRONTEND_PORT="${FRONTEND_PORT:-3000}"

exec "$@"
