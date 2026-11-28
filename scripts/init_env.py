#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: SectorTail environment file (.env) first-time initialization script.
JA: SectorTail 環境設定ファイル (.env) 初回生成スクリプト。

Responsibilities / 役割:
  1. If .env does not exist at the repository root, copy and initialize it from .env.example.
  2. Automatically generate and assign a cryptographically secure random SECRET_KEY.
  3. If an existing .env is present, preserve it untouched without overwriting.
  4. Ensure error reporting if .env.example template is missing.
  5. Operate strictly with Python standard library across Windows, Ubuntu Linux, and Termux.
"""

from __future__ import annotations

import os
import re
import secrets
import sys
from pathlib import Path

# EN: Project root directory and target configuration paths.
# JA: プロジェクトルートディレクトリおよび対象設定ファイルパス。
PROJECT_ROOT = Path(__file__).resolve().parent.parent
ENV_FILE = PROJECT_ROOT / ".env"
ENV_EXAMPLE_FILE = PROJECT_ROOT / ".env.example"

# EN: Recognized placeholder patterns for default SECRET_KEY in templates.
# JA: テンプレート内のデフォルト SECRET_KEY プレースホルダーパターン。
PLACEHOLDER_PATTERN = re.compile(
    r"^SECRET_KEY=(?:change-me-to-a-random-secret-key-at-least-32-chars|sectortail-secret-key-please-change-in-production|sector-tail-secret-key-please-change-in-production|your-secret-key-here)\s*$",
    re.MULTILINE,
)


def generate_secret_key(length_bytes: int = 48) -> str:
    """
    EN: Generate a cryptographically secure random secret key string.
    JA: 暗号学的に安全なランダムシークレットキー文字列を生成する。
    """
    return secrets.token_urlsafe(length_bytes)


def ensure_env_file(quiet: bool = False) -> bool:
    """
    EN: Ensure that .env file exists; initialize from .env.example if missing.
    JA: .env ファイルが存在することを確認し、存在しない場合は .env.example から初期化する。

    Returns:
        bool: True if .env is newly initialized or already present; False on error.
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
        # EN: Replace any generic SECRET_KEY line if exact placeholder does not match.
        # JA: プレースホルダーにマッチしない場合も行頭 SECRET_KEY= を安全なキーへ置換。
        updated_content = re.sub(
            r"^SECRET_KEY=.*$",
            f"SECRET_KEY={new_secret}",
            content,
            count=1,
            flags=re.MULTILINE,
        )

    try:
        if os.name != "nt":
            # EN: Create .env with 0600 permissions atomically so SECRET_KEY is never readable by other local users.
            # JA: SECRET_KEY が他ユーザーから読み取られないよう、.env を最初から 0600 パーミッションで安全に作成する。
            fd = os.open(ENV_FILE, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            with os.fdopen(fd, "w", encoding="utf-8") as fp:
                fp.write(updated_content)
            os.chmod(ENV_FILE, 0o600)
        else:
            ENV_FILE.write_text(updated_content, encoding="utf-8")
        if not quiet:
            print("[init_env] Created .env from .env.example with a generated secure SECRET_KEY.")
        return True
    except OSError as exc:
        print(f"[init_env] ERROR: Failed to write {ENV_FILE}: {exc}", file=sys.stderr)
        return False


def main() -> int:
    """
    EN: CLI execution entrypoint for environment initialization.
    JA: 環境設定初期化のCLI実行エントリーポイント。
    """
    quiet = "--quiet" in sys.argv or "-q" in sys.argv
    success = ensure_env_file(quiet=quiet)
    return 0 if success else 1


if __name__ == "__main__":
    sys.exit(main())
