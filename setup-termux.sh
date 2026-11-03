#!/data/data/com.termux/files/usr/bin/bash
# SectorTail Termux bootstrap. This file is intentionally Termux-only.
#
# tzdata: Android (Termux) にはシステムの IANA タイムゾーン DB がないため
# requirements-termux.txt 経由で tzdata を導入。
# OpenJDK: Minecraft の要求バージョンに応じて利用可能な JDK パッケージを探索。
# Termux ではシステム site-packages への直接インストール運用を行います。
set -euo pipefail
ROOT_DIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"

pkg update -y
pkg install -y python python-psutil nodejs-lts 7zip clang make pkg-config

# ---------------------------------------------------------------------------
# OpenJDK インストール (フォールバックチェーン)
# ---------------------------------------------------------------------------
#   Minecraft 26.1+ は Java 25 以上を要求。Termux の pkg に収載されている
#   バージョンに応じて順次試行します。
# ---------------------------------------------------------------------------
JDK_INSTALLED=""
for jdk in openjdk-25 openjdk-24 openjdk-23 openjdk-21; do
  if pkg install -y "$jdk" 2>/dev/null; then
    JDK_INSTALLED="$jdk"
    printf '[SectorTail] installed %s\n' "$jdk"
    break
  else
    printf '[SectorTail] %s is not available on this Termux, trying next...\n' "$jdk" >&2
  fi
done

if [ -z "$JDK_INSTALLED" ]; then
  printf '[SectorTail] WARN: no OpenJDK package could be installed automatically.\n' >&2
  printf '  Please install one manually, e.g.: pkg install openjdk-21\n' >&2
fi

if [ "$JDK_INSTALLED" != "openjdk-25" ]; then
  printf '\n[SectorTail] NOTE: Minecraft 26.1+ requires Java 25 or newer.\n' >&2
  printf '  This machine has %s installed. It is enough for Minecraft up to the version\n' "${JDK_INSTALLED:-<none>}" >&2
  printf '  supported by that JDK, but Minecraft 26.1+ servers will refuse to start\n' >&2
  printf '  until openjdk-25 becomes available on Termux (or is installed manually).\n' >&2
  printf '  Once available, run:  pkg install openjdk-25\n\n' >&2
fi

python -m pip install --upgrade pip setuptools wheel
python -m pip install -r "$ROOT_DIR/backend/requirements-termux.txt"
( cd "$ROOT_DIR/frontend" && npm install )

# ---------------------------------------------------------------------------
# 環境設定 (.env) の生成 (既存 .env は保護され、安全な SECRET_KEY が割り当てられます)
# ---------------------------------------------------------------------------
python "$ROOT_DIR/scripts/init_env.py"

printf '\nSetup completed. Start SectorTail with:\n  ./start-termux-dev.sh\n# For production, use ./start-termux-prod.sh\n'
