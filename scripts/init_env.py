#!/usr/bin/env python3
"""
scripts/init_env.py — SectorTail 環境設定ファイル (.env) 初回生成スクリプト

役割:
  1. プロジェクトルートに .env が存在しない場合、.env.example を元に .env を自動生成する。
  2. 生成時に SECRET_KEY のプレースホルダーを暗号学的に安全なランダム文字列 (トークン) に自動置換する。
  3. 既存の .env が存在する場合は絶対に上書き・変更・初期化せず、そのまま保護する。
  4. .env.example が存在しない場合はエラー終了し、原因を明示する。
  5. Windows / Ubuntu (Linux) / Android Termux のすべての環境で Python 標準ライブラリのみで動作する。
"""
from __future__ import annotations

import re
import secrets
import sys
from pathlib import Path

# プロジェクトルート (このスクリプト scripts/init_env.py の親ディレクトリ)
PROJECT_ROOT = Path(__file__).resolve().parent.parent
ENV_FILE = PROJECT_ROOT / ".env"
ENV_EXAMPLE_FILE = PROJECT_ROOT / ".env.example"

# SECRET_KEY の既知のプレースホルダーパターン
PLACEHOLDER_PATTERN = re.compile(
    r"^SECRET_KEY=(?:change-me-to-a-random-secret-key-at-least-32-chars|sectortail-secret-key-please-change-in-production|sector-tail-secret-key-please-change-in-production|your-secret-key-here)\s*$",
    re.MULTILINE,
)


def generate_secret_key(length_bytes: int = 48) -> str:
    """暗号学的に安全なランダムシークレットキー文字列を生成する。"""
    return secrets.token_urlsafe(length_bytes)


def ensure_env_file(quiet: bool = False) -> bool:
    """
    .env ファイルが存在することを確認し、存在しない場合は .env.example から初期化する。

    戻り値:
      True: .env が新規生成された、または既に安全に存在する。
      False: 生成に失敗した。
    """
    if ENV_FILE.is_file():
        if not quiet:
            print(f"[init_env] Existing .env file found at {ENV_FILE}. Preserving without changes.")
        return True

    if not ENV_EXAMPLE_FILE.is_file():
        print(
            f"[init_env] ERROR: Template file .env.example not found at {ENV_EXAMPLE_FILE}.",
            file=sys.stderr,
        )
        return False

    try:
        content = ENV_EXAMPLE_FILE.read_text(encoding="utf-8-sig")
    except OSError as exc:
        print(f"[init_env] ERROR: Failed to read {ENV_EXAMPLE_FILE}: {exc}", file=sys.stderr)
        return False

    new_secret = generate_secret_key(48)
    if PLACEHOLDER_PATTERN.search(content):
        updated_content = PLACEHOLDER_PATTERN.sub(f"SECRET_KEY={new_secret}", content, count=1)
    else:
        # プレースホルダーにマッチしない場合も行頭 SECRET_KEY= を置換
        updated_content = re.sub(
            r"^SECRET_KEY=.*$",
            f"SECRET_KEY={new_secret}",
            content,
            count=1,
            flags=re.MULTILINE,
        )

    try:
        ENV_FILE.write_text(updated_content, encoding="utf-8")
        if not quiet:
            print("[init_env] Created .env from .env.example with a generated secure SECRET_KEY.")
        return True
    except OSError as exc:
        print(f"[init_env] ERROR: Failed to write {ENV_FILE}: {exc}", file=sys.stderr)
        return False


def main() -> int:
    quiet = "--quiet" in sys.argv or "-q" in sys.argv
    success = ensure_env_file(quiet=quiet)
    return 0 if success else 1


if __name__ == "__main__":
    sys.exit(main())
