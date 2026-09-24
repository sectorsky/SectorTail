#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"

command -v sudo >/dev/null || { echo "sudo is required." >&2; exit 1; }
sudo apt-get update
# [F-141] tmux を追加 (start-ubuntu-dev.sh / start-ubuntu-prod.sh が
# tmux セッション運用を前提とするため、セットアップで必ず導入する)。
sudo apt-get install -y python3 python3-venv python3-pip p7zip-full curl ca-certificates tmux
# [F-142] Python バージョンチェック (pyproject.toml の target-version = py311、
# core/security.py 等が 3.11 構文を使用)。Ubuntu 22.04 既定の 3.10 では
# 要件未達のため、未達なら導入手順を示して明示的に停止する
# (setup-windows.ps1 のバージョン検査と同等の防御)。
if ! python3 -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)'; then
  echo "ERROR: Python 3.11 or later is required (found: $(python3 --version 2>&1))." >&2
  echo "  Ubuntu 22.04 (dead snakes PPA の例):" >&2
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
python -m pip install --upgrade pip
python -m pip install -r backend/requirements.txt
( cd frontend && npm ci )

if [[ ! -f .env ]]; then cp .env.example .env; fi
# [修正] .env.example のプレースホルダーは
#   "change-me-to-a-random-secret-key-at-least-32-chars" であり、
#   従来の比較対象 "sector-tail-secret-key-please-change-in-production"
#   (config.py 側のPythonハードコードのデフォルト値) とは異なる文字列だった。
#   一致しない条件式のため、このランダム生成が一度も実行されず、
#   .env.example のプレースホルダーがそのまま本番のSECRET_KEYとして
#   残ってしまう欠陥があった。
if grep -q '^SECRET_KEY=change-me-to-a-random-secret-key-at-least-32-chars$' .env; then
  secret="$(python - <<'PY'
import secrets
print(secrets.token_urlsafe(48))
PY
)"
  sed -i "s#^SECRET_KEY=.*#SECRET_KEY=${secret}#" .env
fi
chmod +x start-ubuntu-dev.sh start-ubuntu-prod.sh
printf '%s\n' 'Setup complete. Use ./start-ubuntu-dev.sh or ./start-ubuntu-prod.sh.'
