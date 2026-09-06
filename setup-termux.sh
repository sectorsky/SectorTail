#!/data/data/com.termux/files/usr/bin/bash
# SectorTail Termux bootstrap. This file is intentionally Termux-only.
#
# [今回修正] tzdata の導入を明示。
#   Termux (Android) にはシステムの IANA tz database (/usr/share/zoneinfo) が
#   無く、APScheduler / tzlocal / zoneinfo が起動時に
#   ZoneInfoNotFoundError('No time zone found with key Asia/Tokyo') で失敗する。
#   pip の `tzdata` パッケージ (pure Python) を requirements-termux.txt に
#   追加したため、このスクリプトの pip install で自動導入される。
#   コード側にも pytz/UTC へのフォールバックを入れているため、
#   tzdata が入っていなくても起動自体は失敗しない (二重の防御)。
#
# [不具合2 修正] openjdk-25 が Termux の pkg リポジトリにまだ無いバージョンでも
#   セットアップが失敗しないよう、openjdk-25 → 24 → 23 → 21 の順に候補を試し、
#   最初に成功したものを採用する。Minecraft 26.1+ は Java 25 を要求するため、
#   最終的に openjdk-25 が入っていないと起動時に PaperMC が拒否するが、
#   その場合はコード側 (java_manager.py) のフォールバック探索と警告ログで
#   ユーザーに明示する。Windows / Ubuntu の挙動には影響しない。
#
# [venv対応の見送りについて]
#   Ubuntu / Windows は python -m venv で仮想環境を作る運用に統一しているが、
#   Termux では見送り、システムPythonへ直接 pip install する従来方式に戻した。
#   理由: Termux で --system-site-packages venv を使うと、pkg 側で導入した
#   python-psutil を venv からも見えるようにできる一方、システム側に既に
#   同名パッケージがあると pip が "Requirement already satisfied" と判断して
#   venv 内には実体 (.venv/bin/uvicorn 等の実行ファイル含む) を一切
#   インストールしない、という罠がある。--ignore-installed で回避を試みたが
#   Termux 環境では別のビルド関連エラーが多発し、venv化のメリットに対して
#   トラブルシューティングコストが見合わないと判断し、システムワイド運用に
#   戻すことにした。
set -euo pipefail
ROOT_DIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"

pkg update -y
pkg install -y python python-psutil nodejs-lts 7zip clang make pkg-config

# ---------------------------------------------------------------------------
# [不具合2 修正] OpenJDK インストール (フォールバックチェーン)
# ---------------------------------------------------------------------------
#   Minecraft 26.1+ は Java 25 以上を要求する。Termux の pkg には
#   openjdk-25 が未収載/準備中のことがあるため、以下の順で試行し、
#   1 つでも成功すればそこで打ち切る。全部失敗しても set -e で落とさない
#   (最終的に手動で導入してもらう想定なので警告のみ)。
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
# [F-020] .env 自動生成 + SECRET_KEY ランダム割り当て
#   本番モード (APP_DEBUG=false) では既定 SECRET_KEY のままでは起動を拒否する
#   ようになったため、初回セットアップ時に .env を自動生成し、
#   SECRET_KEY に暗号学的に安全な乱数を自動割り当てする。
#   既存 .env は上書きしない (冪等)。
# ---------------------------------------------------------------------------
if [ ! -f "$ROOT_DIR/.env" ] && [ -f "$ROOT_DIR/.env.example" ]; then
  cp "$ROOT_DIR/.env.example" "$ROOT_DIR/.env"
  NEW_SECRET="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')"
  sed -i "s|^SECRET_KEY=.*|SECRET_KEY=$NEW_SECRET|" "$ROOT_DIR/.env"
  printf '[SectorTail] .env created from .env.example with a random SECRET_KEY.\n'
fi

printf '\nSetup completed. Start SectorTail with:\n  ./start-termux-dev.sh
# For production, use ./start-termux-prod.sh\n'
