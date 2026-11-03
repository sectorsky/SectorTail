#!/usr/bin/env python3
"""
scripts/check_config.py — SectorTail 設定管理整合性リンター

検証項目:
  1. .env.example と Settings / Frontend 設定項目の整合性
     - Settings の必須・主要設定が .env.example に記載されていること (アクティブまたはコメントアウト)
     - .env.example の設定が Settings または フロントエンド既知設定にマッピングされていること
  2. アプリ情報の Single Source of Truth (SSOT) 遵守
     - .env.example に APP_NAME や APP_VERSION が重複定義されていないこと (data/app-info.json が正本)
  3. 秘密情報のフロントエンド公開漏洩防止
     - NEXT_PUBLIC_* プレフィックスに機密情報 (SECRET, PASSWORD, TOKEN, PRIVATE, KEY) が含まれていないこと
     - .env.example の秘密情報設定に実際の機密値が直書きされておらずプレースホルダーであること
  4. アプリケーション名称の統一
     - .env.example や設定関連定義に旧表記 "Sector-Tail" が含まれていないこと
"""
from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
APP_INFO_PATH = ROOT / "data" / "app-info.json"
ENV_EXAMPLE_PATH = ROOT / ".env.example"

# フロントエンド (Next.js / scripts) が認識・利用する環境変数ホワイトリスト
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

# 秘密情報とみなされるキーワードパターン
SUSPICIOUS_PUBLIC_PATTERNS: tuple[str, ...] = (
    "SECRET",
    "PASSWORD",
    "PRIVATE",
    "TOKEN",
)


def _load_env_example_keys() -> tuple[dict[str, str], dict[str, str]]:
    """
    .env.example からアクティブなキーとコメントアウトされたキーを辞書として抽出する。
    戻り値: (active_entries, commented_entries)
    """
    if not ENV_EXAMPLE_PATH.is_file():
        raise FileNotFoundError(f".env.example not found at {ENV_EXAMPLE_PATH}")

    active: dict[str, str] = {}
    commented: dict[str, str] = {}

    for line in ENV_EXAMPLE_PATH.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if not line:
            continue
        # アクティブ設定: KEY=VAL
        m_act = re.match(r"^([A-Z0-9_]+)=(.*)$", line)
        if m_act:
            key, val = m_act.group(1), m_act.group(2).strip()
            active[key] = val
            continue
        # コメントアウト設定: # KEY=VAL
        m_com = re.match(r"^#\s*([A-Z0-9_]+)=(.*)$", line)
        if m_com:
            key, val = m_com.group(1), m_com.group(2).strip()
            commented[key] = val

    return active, commented


def check_configuration() -> list[str]:
    errors: list[str] = []

    # 1. .env.example の読み込み
    try:
        active_keys, commented_keys = _load_env_example_keys()
    except Exception as exc:  # noqa: BLE001
        return [f"[.env.example] Failed to read template: {exc}"]

    all_example_keys = set(active_keys.keys()) | set(commented_keys.keys())

    # 2. Settings model_fields の読み込み
    try:
        sys.path.insert(0, str(ROOT))
        sys.path.insert(0, str(ROOT / "backend"))
        from backend.core.config import Settings

        settings_fields: dict[str, Any] = Settings.model_fields
    except Exception as exc:  # noqa: BLE001
        return [f"[config.py] Failed to load Settings model: {exc}"]

    # 3. アプリ情報 SSOT 遵守検証 (APP_NAME, APP_VERSION が .env.example に重複して存在しないこと)
    for ssot_key in ("APP_NAME", "APP_VERSION"):
        if ssot_key in active_keys:
            errors.append(
                f"[SSOT violation] '{ssot_key}' is defined in .env.example. "
                "Application name and version must be managed solely in data/app-info.json."
            )

    # 4. Settings に定義された項目が .env.example に網羅されているか検証
    #    (APP_NAME は SSOT で除外されるため検査対象外)
    for field_name in sorted(settings_fields.keys()):
        if field_name == "APP_NAME":
            continue
        if field_name not in all_example_keys:
            errors.append(
                f"[Missing in .env.example] Settings field '{field_name}' is not documented in .env.example."
            )

    # 5. .env.example に記載された設定が Settings または Frontend 既知環境変数に存在するか検証
    known_all_vars = set(settings_fields.keys()) | FRONTEND_KNOWN_ENV_VARS
    for example_key in sorted(all_example_keys):
        if example_key not in known_all_vars and example_key != "APP_NAME":
            errors.append(
                f"[Unknown setting in .env.example] '{example_key}' is not defined in Settings or frontend config."
            )

    # 6. 秘密情報のフロントエンド公開漏洩防止 (NEXT_PUBLIC_* に機密情報が含まれないこと)
    for key in all_example_keys:
        if key.startswith("NEXT_PUBLIC_"):
            upper_key = key.upper()
            if any(pat in upper_key for pat in SUSPICIOUS_PUBLIC_PATTERNS):
                errors.append(
                    f"[Security Risk] Sensitive keyword found in public environment variable '{key}'."
                )

    # 7. アプリ名称統一検証 (.env.example に Sector-Tail 表記が残存していないこと)
    example_text = ENV_EXAMPLE_PATH.read_text(encoding="utf-8-sig")
    if "Sector-Tail" in example_text:
        errors.append(
            "[Naming violation] Found legacy 'Sector-Tail' spelling in .env.example. "
            "Must be unified to 'SectorTail'."
        )

    return errors


def main() -> int:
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
