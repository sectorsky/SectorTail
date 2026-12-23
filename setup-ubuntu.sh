#!/usr/bin/env bash
# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later
# ==============================================================================
# EN: SectorTail environment bootstrap script for Ubuntu and POSIX Linux.
# JA: UbuntuおよびPOSIX Linux環境向けSectorTail環境セットアップスクリプト。
# ==============================================================================
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"

command -v sudo >/dev/null || { echo "sudo is required." >&2; exit 1; }
sudo apt-get update

# EN: Install system dependencies, development headers for C extensions (Pillow, etc.), and tmux.
# JA: C拡張ビルド用ヘッダ (Pillow等)、tmux、および基本システムパッケージをインストールする。
sudo apt-get install -y \
  python3 python3-venv python3-pip python3-dev \
  build-essential libjpeg-dev zlib1g-dev libpng-dev libwebp-dev libfreetype-dev \
  p7zip-full curl ca-certificates tmux

# EN: Ensure Python 3.11 or later runtime is installed.
# JA: Python 3.11 以上のランタイムが導入されていることを検証する。
if ! python3 -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)'; then
  echo "ERROR: Python 3.11 or later is required (found: $(python3 --version 2>&1))." >&2
  echo "  Ubuntu 22.04 (deadsnakes PPA example):" >&2
  echo "    sudo add-apt-repository ppa:deadsnakes/ppa && sudo apt-get update" >&2
  echo "    sudo apt-get install -y python3.11 python3.11-venv" >&2
  echo "  Then re-run using python3.11." >&2
  exit 1
fi

# EN: Ensure Node.js 20.9.0 or later runtime is installed (required by Next.js 16); install the Docker image major when missing.
# JA: Node.js 20.9.0 以上のランタイムが導入されていることを検証し (Next.js 16 要件)、なければ Docker イメージと同じメジャー版を導入する。
if ! command -v node >/dev/null || ! node -e 'const [maj, min] = process.versions.node.split(".").map(Number); process.exit(maj > 20 || (maj === 20 && min >= 9) ? 0 : 1)'; then
  curl -fsSL https://deb.nodesource.com/setup_22.x | sudo -E bash -
  sudo apt-get install -y nodejs
fi

# EN: Create Python virtual environment and activate it.
# JA: Python 仮想環境を作成しアクティベートする。
python3 -m venv .venv
. .venv/bin/activate

# EN: Enable PyO3 stable ABI forward compatibility for pydantic-core builds.
# JA: pydantic-core 等のビルドのため PyO3 Stable ABI 互換性を有効化する。
export PYO3_USE_ABI3_FORWARD_COMPATIBILITY=1

python -m pip install --upgrade pip
python -m pip install -r backend/requirements.txt
( cd frontend && env -u NODE_ENV -u NPM_CONFIG_PRODUCTION -u NPM_CONFIG_OMIT npm ci --include=dev )

# EN: Initialize .env configuration file on first setup with secure random SECRET_KEY.
# JA: 初回セットアップ時に安全な SECRET_KEY を自動生成して .env を作成する (既存 .env は保護)。
python scripts/init_env.py

chmod +x setup-ubuntu.sh install-ubuntu-service.sh start-ubuntu-dev.sh start-ubuntu-dev-concurrently.sh start-ubuntu-prod.sh rollback.sh
printf '%s\n' 'Setup complete. Use ./start-ubuntu-dev.sh or ./start-ubuntu-prod.sh.'
printf '%s\n' 'For hardened systemd deployment under dedicated user sectortail, run: sudo bash install-ubuntu-service.sh'
