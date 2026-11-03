#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"

command -v sudo >/dev/null || { echo "sudo is required." >&2; exit 1; }
sudo apt-get update
# tmux: バックグラウンドセッション運用に必要なツールを導入
# Pillow / C拡張のソースビルドに必要な開発ヘッダおよびライブラリを導入
sudo apt-get install -y \
  python3 python3-venv python3-pip python3-dev \
  build-essential libjpeg-dev zlib1g-dev libpng-dev libwebp-dev libfreetype-dev \
  p7zip-full curl ca-certificates tmux

# Python バージョンチェック (3.11 以上が必要)
if ! python3 -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)'; then
  echo "ERROR: Python 3.11 or later is required (found: $(python3 --version 2>&1))." >&2
  echo "  Ubuntu 22.04 (deadsnakes PPA の例):" >&2
  echo "    sudo add-apt-repository ppa:deadsnakes/ppa && sudo apt-get update" >&2
  echo "    sudo apt-get install -y python3.11 python3.11-venv" >&2
  echo "  その後 'alias python3=python3.11' 相当で再実行してください。" >&2
  exit 1
fi
if ! command -v node >/dev/null || [ "$(node -p 'process.versions.node.split(".")[0]')" -lt 18 ]; then
  curl -fsSL https://deb.nodesource.com/setup_20.x | sudo -E bash -
  sudo apt-get install -y nodejs
fi

python3 -m venv .venv
. .venv/bin/activate

# PyO3 (pydantic-core 等) の Stable ABI ビルド互換性を有効化
export PYO3_USE_ABI3_FORWARD_COMPATIBILITY=1

python -m pip install --upgrade pip
python -m pip install -r backend/requirements.txt
( cd frontend && npm ci )

# 初回環境設定 (.env) の生成 (既存 .env は保持され、安全な SECRET_KEY が割り当てられます)
python scripts/init_env.py

chmod +x start-ubuntu-dev.sh start-ubuntu-prod.sh
printf '%s\n' 'Setup complete. Use ./start-ubuntu-dev.sh or ./start-ubuntu-prod.sh.'
