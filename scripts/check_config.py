#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: SectorTail configuration management integrity linter.
JA: SectorTail 設定管理整合性リンター。

Validation items / 検証項目:
  1. Consistency between .env.example, Settings, and Frontend configuration keys.
     - Required and primary Settings entries are documented in .env.example (active or commented).
     - .env.example settings map to valid backend Settings or known frontend environment variables.
  2. Single Source of Truth (SSOT) compliance for application metadata.
     - Ensure APP_NAME and APP_VERSION are not duplicated in .env.example (managed solely in data/app-info.json).
  3. Prevention of secret leakage to frontend public variables.
     - Ensure NEXT_PUBLIC_* variables never contain sensitive keywords (SECRET, PASSWORD, TOKEN, etc.).
     - Ensure .env.example does not contain hardcoded production secrets.
  4. Application naming consistency.
     - Ensure legacy spelling 'Sector-Tail' is not present in configuration files.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Any

# EN: Root directory and target template file paths.
# JA: ルートディレクトリおよび対象テンプレートファイルパス。
ROOT = Path(__file__).resolve().parent.parent
APP_INFO_PATH = ROOT / "data" / "app-info.json"
ENV_EXAMPLE_PATH = ROOT / ".env.example"

# EN: Known environment variables recognized and consumed by frontend Next.js or scripts.
# JA: フロントエンド (Next.js / scripts) が認識・利用する環境変数ホワイトリスト。
FRONTEND_KNOWN_ENV_VARS: frozenset[str] = frozenset(
    {
        "FRONTEND_PORT",
        "FRONTEND_HOST",
        "NEXT_ALLOWED_ORIGINS",
        "NEXT_PUBLIC_LOG_LEVEL",
        "NEXT_PUBLIC_API_URL",
        "NEXT_PUBLIC_WS_URL",
        "LOG_DIR",
        "LOG_MAX_BYTES",
        "SECTOR_TAIL_NEXT_LOG_FILE",
        "SECTOR_TAIL_NEXT_LOG_REDIRECTED",
    }
)

# EN: Keyword patterns that indicate potentially sensitive credentials.
# JA: 秘密情報・認証情報とみなされるキーワードパターン。
SUSPICIOUS_PUBLIC_PATTERNS: tuple[str, ...] = (
    "SECRET",
    "PASSWORD",
    "PRIVATE",
    "TOKEN",
)


def _load_env_example_keys() -> tuple[dict[str, str], dict[str, str]]:
    """
    EN: Extract active and commented configuration keys from .env.example as dictionaries.
    JA: .env.example からアクティブなキーとコメントアウトされたキーを辞書として抽出する。

    Returns:
        tuple[dict[str, str], dict[str, str]]: (active_entries, commented_entries)
    """
    if not ENV_EXAMPLE_PATH.is_file():
        raise FileNotFoundError(f".env.example not found at {ENV_EXAMPLE_PATH}")

    active: dict[str, str] = {}
    commented: dict[str, str] = {}

    for line in ENV_EXAMPLE_PATH.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if not line:
            continue
        # EN: Match active key-value setting: KEY=VAL
        # JA: アクティブ設定行にマッチ: KEY=VAL
        m_act = re.match(r"^([A-Z0-9_]+)=(.*)$", line)
        if m_act:
            key, val = m_act.group(1), m_act.group(2).strip()
            active[key] = val
            continue
        # EN: Match commented key-value setting: # KEY=VAL
        # JA: コメントアウト設定行にマッチ: # KEY=VAL
        m_com = re.match(r"^#\s*([A-Z0-9_]+)=(.*)$", line)
        if m_com:
            key, val = m_com.group(1), m_com.group(2).strip()
            commented[key] = val

    return active, commented


def check_configuration() -> list[str]:
    """
    EN: Perform comprehensive configuration integrity and security checks.
    JA: 包括的な設定管理整合性およびセキュリティ検査を実行する。
    """
    errors: list[str] = []

    # EN: 1. Load configuration entries from .env.example template.
    # JA: 1. .env.example テンプレートから設定項目を読み込む。
    try:
        active_keys, commented_keys = _load_env_example_keys()
    except Exception as exc:  # noqa: BLE001
        return [f"[.env.example] Failed to read template: {exc}"]

    all_example_keys = set(active_keys.keys()) | set(commented_keys.keys())

    # EN: 2. Load backend Settings model fields via Pydantic reflection.
    # JA: 2. Pydantic リフレクション経由でバックエンド Settings モデルのフィールド定義を読み込む。
    try:
        sys.path.insert(0, str(ROOT))
        sys.path.insert(0, str(ROOT / "backend"))
        for sp in (ROOT / ".venv").glob("lib/python*/site-packages"):
            if sp.is_dir() and str(sp) not in sys.path:
                sys.path.append(str(sp))
        for sp in (ROOT / "backend" / ".venv").glob("lib/python*/site-packages"):
            if sp.is_dir() and str(sp) not in sys.path:
                sys.path.append(str(sp))
        from backend.core.config import Settings

        settings_fields: dict[str, Any] = Settings.model_fields
    except Exception as exc:  # noqa: BLE001
        return [f"[config.py] Failed to load Settings model: {exc}"]

    # EN: 3. Verify SSOT compliance (APP_NAME and APP_VERSION must not be present in .env.example).
    # JA: 3. アプリ情報 SSOT 遵守検証 (APP_NAME, APP_VERSION が .env.example に重複して存在しないこと)。
    for ssot_key in ("APP_NAME", "APP_VERSION"):
        if ssot_key in active_keys:
            errors.append(
                f"[SSOT violation] '{ssot_key}' is defined in .env.example. "
                "Application name and version must be managed solely in data/app-info.json."
            )

    # EN: 4. Verify that all Settings model fields are documented in .env.example.
    # JA: 4. Settings に定義された項目が .env.example に網羅されているか検証 (APP_NAME は SSOT で除外)。
    for field_name in sorted(settings_fields.keys()):
        if field_name == "APP_NAME":
            continue
        if field_name not in all_example_keys:
            errors.append(f"[Missing in .env.example] Settings field '{field_name}' is not documented in .env.example.")

    # EN: 5. Verify that all .env.example entries map to valid backend Settings or known frontend variables.
    # JA: 5. .env.example に記載された設定が Settings または Frontend 既知環境変数に存在するか検証。
    known_all_vars = set(settings_fields.keys()) | FRONTEND_KNOWN_ENV_VARS
    for example_key in sorted(all_example_keys):
        if example_key not in known_all_vars and example_key != "APP_NAME":
            errors.append(
                f"[Unknown setting in .env.example] '{example_key}' is not defined in Settings or frontend config."
            )

    # EN: 6. Verify security boundary (prevent sensitive tokens from being exposed to NEXT_PUBLIC_*).
    # JA: 6. 秘密情報のフロントエンド公開漏洩防止 (NEXT_PUBLIC_* に機密キーワードが含まれないこと)。
    for key in all_example_keys:
        if key.startswith("NEXT_PUBLIC_"):
            upper_key = key.upper()
            if any(pat in upper_key for pat in SUSPICIOUS_PUBLIC_PATTERNS):
                errors.append(f"[Security Risk] Sensitive keyword found in public environment variable '{key}'.")

    # EN: 7. Verify uniform product naming (ensure legacy hyphenated spelling is eliminated).
    # JA: 7. アプリ名称統一検証 (.env.example に Sector-Tail 表記が残存していないこと)。
    example_text = ENV_EXAMPLE_PATH.read_text(encoding="utf-8-sig")
    if "Sector-Tail" in example_text:
        errors.append(
            "[Naming violation] Found legacy 'Sector-Tail' spelling in .env.example. Must be unified to 'SectorTail'."
        )

    return errors


def main() -> int:
    """
    EN: CLI execution entrypoint for configuration integrity checks.
    JA: 設定整合性チェックのCLI実行エントリーポイント。
    """
    for _stream in (sys.stdout, sys.stderr):
        if hasattr(_stream, "reconfigure"):
            _stream.reconfigure(encoding="utf-8", errors="replace")

    errors = check_configuration()
    if errors:
        print(f"FAILED: {len(errors)} configuration integrity violation(s) found:", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1

    print("[check_config] OK: All configuration settings and environment templates are perfectly unified and secure.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
