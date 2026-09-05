#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"

command -v sudo >/dev/null || { echo "sudo is required." >&2; exit 1; }
sudo apt-get update
sudo apt-get install -y python3 python3-venv python3-pip p7zip-full curl ca-certificates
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
