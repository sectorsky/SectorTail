#!/data/data/com.termux/files/usr/bin/bash
# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later
# ==============================================================================
# EN: SectorTail environment bootstrap script for Android Termux environments.
# JA: Android Termux 環境向けSectorTail環境セットアップスクリプト。
# ==============================================================================
set -euo pipefail
ROOT_DIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"

# EN: Update package catalog and install required system utilities and build tools.
# JA: パッケージカタログを更新し、必要なシステムユーティリティおよびビルドツールを導入する。
pkg update -y
pkg install -y python python-psutil python-pillow libjpeg-turbo libpng zlib freetype nodejs-lts 7zip clang make pkg-config

# ---------------------------------------------------------------------------
# EN: OpenJDK installation with fallback search chain across available versions.
# JA: 利用可能なバージョンに応じた OpenJDK パッケージの探索とインストール。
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
  printf '\n[SectorTail] NOTE: Modern Minecraft versions require newer Java runtimes.\n' >&2
  printf '  This machine has %s installed. Servers will run up to the supported version.\n' "${JDK_INSTALLED:-<none>}" >&2
fi

# EN: Enable PyO3 stable ABI forward compatibility for pydantic-core builds on newer Termux Python versions.
# JA: 新しい Termux Python 環境で pydantic-core をビルドするための PyO3 Stable ABI 前方互換を有効化する。
export PYO3_USE_ABI3_FORWARD_COMPATIBILITY=1

# EN: Install Python backend requirements directly into Termux site-packages.
# JA: Termux のシステム site-packages に直接バックエンド依存パッケージをインストールする。
python -m pip install --upgrade pip setuptools wheel
python -m pip install -r "$ROOT_DIR/backend/requirements-termux.txt"
( cd "$ROOT_DIR/frontend" && env -u NODE_ENV -u NPM_CONFIG_PRODUCTION -u NPM_CONFIG_OMIT npm install --include=dev )

# EN: Initialize .env configuration file on first setup with secure random SECRET_KEY.
# JA: 初回セットアップ時に安全な SECRET_KEY を自動生成して .env を作成する (既存 .env は保護)。
python "$ROOT_DIR/scripts/init_env.py"

chmod +x "$ROOT_DIR/start-termux.sh" "$ROOT_DIR/start-termux-dev.sh" "$ROOT_DIR/start-termux-prod.sh" "$ROOT_DIR/rollback.sh"
printf '\nSetup completed. Start SectorTail with:\n  ./start-termux-dev.sh\n# For production, use ./start-termux-prod.sh\n'
