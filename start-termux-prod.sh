#!/data/data/com.termux/files/usr/bin/bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
# [修正] Termux は venv 運用をやめ、システムPythonへ直接 pip install する
#   従来方式に戻したため、.venv の存在チェック/activate は行わない。
#   uvicorn はシステムPythonの site-packages にインストールされている前提。
command -v uvicorn >/dev/null || { echo "Run ./setup-termux.sh first." >&2; exit 1; }
export HOST="${HOST:-0.0.0.0}" PORT="${PORT:-11443}" PYTHONPATH="${PYTHONPATH:-$PWD:$PWD/backend}" NODE_ENV="production"
nohup uvicorn backend.main:app --host "$HOST" --port "$PORT" --workers 1 >> sector-tail.log 2>&1 &
echo $! > sector-tail.pid
echo "SectorTail production backend started with PID $(cat sector-tail.pid)."

# [修正] このスクリプトは元々 backend (uvicorn) しか起動しておらず、
#   frontend (Next.js, port 3000) が一切立ち上がっていなかったため
#   localhost:3000 にアクセス拒否されていた。start-windows-prod.bat と同様に
#   本番ビルド (npm run build) してから npm run start を起動する。
#   build から start まで一連の処理全体を nohup で包み、途中で build 中に
#   ターミナルが閉じても (SIGHUP) 処理が中断しないようにする。
nohup bash -c "cd frontend && NODE_ENV=production npm run build && npm run start" >> sector-tail-frontend.log 2>&1 &
echo $! > sector-tail-frontend.pid
echo "SectorTail production frontend started with PID $(cat sector-tail-frontend.pid)."
