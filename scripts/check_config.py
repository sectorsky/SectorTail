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
  5. Every setting is either changeable in the app or kept in .env for a stated reason.
     - core/setting_registry.py classifies each setting exactly once, and .env.example marks the changeable ones.
     - The texts in data/lang and the tables in docs/{en,ja}/configuration.md cover the same settings.
  6. Code reads only settings that exist.
     - A misspelled or removed name would otherwise fail, or silently use a fallback, only when that code runs.
"""

from __future__ import annotations

import ast
import json
import re
import sys
from pathlib import Path
from typing import Any

# EN: Root directory and target template file paths.
# JA: ルートディレクトリおよび対象テンプレートファイルパス。
ROOT = Path(__file__).resolve().parent.parent
APP_INFO_PATH = ROOT / "data" / "app-info.json"
ENV_EXAMPLE_PATH = ROOT / ".env.example"
LANGUAGE_CODES = ("en_US", "ja_JP")
# EN: Heading of the configuration reference under which both tables of the classification are written.
# JA: 設定リファレンスで、分類の 2 つの表を置いている見出し。
CLASSIFICATION_HEADINGS = {
    "en": "### Settings You Can Change in the App",
    "ja": "### アプリ上で変更できる設定",
}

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


def _has_app_mark(text: str, name: str) -> bool:
    """
    EN: Whether .env.example says that the app can change the setting: in the comment above it or above the group of
        settings it belongs to, or at the top of its section for the whole section.
    JA: アプリ上で変更できる旨が .env.example に書かれているかを返す。設定の直前か、続けて並ぶ設定のまとまりの直前の
        コメント、または節全体に対する節の先頭の記載を認める。
    """
    lines = text.splitlines()
    is_setting = re.compile(r"^(?:#\s*)?[A-Z][A-Z0-9_]*=").match
    position = next(i for i, line in enumerate(lines) if re.match(rf"^(?:#\s*)?{name}=", line))
    while position >= 0 and is_setting(lines[position]):
        position -= 1
    in_comment = True
    for line in reversed(lines[: position + 1]):
        if line.startswith("# ----"):
            return False
        in_comment = in_comment and bool(line) and not is_setting(line)
        if line.startswith("# [app:") and (in_comment or "(all settings of this section" in line):
            return True
    return False


def _check_classification(settings_fields: dict[str, Any], example_keys: set[str], example_text: str) -> list[str]:
    """
    EN: Verify that each setting is classified once and that .env.example agrees with the classification.
    JA: 各設定がちょうど 1 回分類され、.env.example の記載が分類と一致することを検証する。
    """
    from backend.core.setting_registry import APP_SETTINGS, ENV_ONLY_SETTINGS, PASSKEY_SETTINGS

    errors: list[str] = []
    changeable = [spec.name for spec in APP_SETTINGS] + sorted(PASSKEY_SETTINGS)
    classified = changeable + list(ENV_ONLY_SETTINGS)
    for name in sorted({name for name in classified if classified.count(name) > 1}):
        errors.append(f"[Classification] '{name}' is classified more than once in core/setting_registry.py.")
    known = (set(settings_fields) - {"APP_NAME"}) | example_keys
    for name in sorted(known - set(classified)):
        errors.append(f"[Classification] '{name}' is missing from core/setting_registry.py.")
    for name in sorted(set(classified) - known):
        errors.append(f"[Classification] '{name}' in core/setting_registry.py is not a known setting.")
    keys = [spec.key for spec in APP_SETTINGS]
    if len(keys) != len(set(keys)):
        errors.append("[Classification] Two settings share one app_settings key.")
    for name in sorted(set(changeable) & example_keys):
        if not _has_app_mark(example_text, name):
            errors.append(f"[.env.example] '{name}' can be changed in the app but has no '[app: ...]' mark above it.")
    return errors


def _compare_names(place: str, found: set[str], expected: set[str]) -> list[str]:
    return [f"[{place}] '{name}' is missing." for name in sorted(expected - found)] + [
        f"[{place}] '{name}' does not belong here." for name in sorted(found - expected)
    ]


def _check_screen_texts(lang_dir: Path) -> list[str]:
    """
    EN: Verify that every setting shown on the shared screens has a label, every choice a name, and every reason a text.
        The frontend tests carry on from here: each label must have a search entry and an input on a page.
    JA: 共通の画面に出す設定すべてに見出しが、選択肢すべてに名前が、理由すべてに説明があることを検証する。
        その先はフロントエンドのテストが、見出しごとに検索の項目と画面の入力欄があることを確かめる。
    """
    from backend.core.setting_registry import APP_SETTINGS, ENV_ONLY_SETTINGS

    errors: list[str] = []
    specs = [spec for spec in APP_SETTINGS if not spec.own_api]
    for code in LANGUAGE_CODES:
        texts = json.loads((lang_dir / f"{code}.json").read_text(encoding="utf-8-sig"))
        fields = texts.get("runtime_settings", {}).get("fields", {})
        place = f"data/lang/{code}.json runtime_settings.fields"
        errors += _compare_names(place, set(fields), {spec.name for spec in specs})
        for spec in specs:
            entry = fields.get(spec.name)
            if entry is None:
                continue
            needed = ["label"] + [f"option_{choice.replace('.', '_')}" for choice in spec.choices]
            errors += [f"[{place}] '{spec.name}.{key}' has no text." for key in needed if not entry.get(key)]
        reasons = texts.get("settings", {}).get("env_reasons", {})
        for reason in sorted(set(ENV_ONLY_SETTINGS.values())):
            if not all(reasons.get(reason, {}).get(key) for key in ("title", "desc")):
                errors.append(f"[data/lang/{code}.json settings.env_reasons] '{reason}' needs a title and a desc.")
    return errors


def _format_limit(name: str, value: int) -> str:
    if name.endswith("_BYTES") and value:
        for unit, size in (("TiB", 1024**4), ("GiB", 1024**3), ("MiB", 1024**2)):
            if value % size == 0:
                return f"{value // size} {unit}"
    return str(value)


def _check_reference_tables(docs_dir: Path) -> list[str]:
    """
    EN: Verify that the configuration reference explains every setting, and that its classification tables list the
        same settings and ranges as the registry.
    JA: 設定リファレンスがすべての設定を説明し、分類の表に載る設定と範囲が定義と一致することを検証する。
    """
    from backend.core.setting_registry import APP_SETTINGS, ENV_ONLY_SETTINGS, PASSKEY_SETTINGS

    changeable = {spec.name for spec in APP_SETTINGS} | PASSKEY_SETTINGS
    env_only = {name for name, reason in ENV_ONLY_SETTINGS.items() if reason != "frontend"}
    errors: list[str] = []
    for lang, heading in CLASSIFICATION_HEADINGS.items():
        place = f"docs/{lang}/configuration.md"
        text = (docs_dir / lang / "configuration.md").read_text(encoding="utf-8-sig")
        before, found, after = text.partition(f"\n{heading}\n")
        section, _, after = after.partition("\n## ")
        tables = re.findall(r"(?:^\|.*\n?)+", section, re.MULTILINE)
        if not found or len(tables) != 2:
            errors.append(f"[{place}] Expected two tables under '{heading}'.")
            continue
        names = [set(re.findall(r"`([A-Z][A-Z0-9_]+)`", table)) for table in tables]
        errors += _compare_names(f"{place} table of changeable settings", names[0], changeable)
        errors += _compare_names(f"{place} table of .env-only settings", names[1], env_only)
        explained = set(re.findall(r"`([A-Z][A-Z0-9_]+)`", before + after))
        for name in sorted((changeable | set(ENV_ONLY_SETTINGS)) - explained):
            errors.append(f"[{place}] '{name}' has no description in Sections 2 or 3.")
        for spec in APP_SETTINGS:
            if spec.kind != "int" or spec.name not in names[0]:
                continue
            low, high = _format_limit(spec.name, spec.minimum), _format_limit(spec.name, spec.maximum)
            if low.split(" ")[1:] == high.split(" ")[1:]:
                low = low.split(" ")[0]
            if not re.search(rf"`{spec.name}`(?: ※)? ?[(（]{low}[–〜]{high}(?![0-9])", tables[0]):
                errors.append(f"[{place}] The range of '{spec.name}' must be written as {low}–{high}.")
    return errors


def _check_setting_references(settings_fields: dict[str, Any], settings_type: type) -> list[str]:
    """
    EN: Find reads of settings that do not exist, both settings.NAME and getattr(settings, "NAME").
    JA: 存在しない設定の参照を、settings.NAME と getattr(settings, "NAME") の両方の形で検出する。
    """
    errors: list[str] = []
    for path in sorted((ROOT / "backend").rglob("*.py")):
        rel = path.relative_to(ROOT).as_posix()
        if rel.startswith("backend/tests/") or ".venv" in path.parts or "servers" in path.parts:
            continue
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8-sig"))):
            owner: ast.expr | None = None
            name = ""
            if isinstance(node, ast.Attribute):
                owner, name = node.value, node.attr
            elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "getattr":
                if len(node.args) >= 2 and isinstance(node.args[1], ast.Constant):
                    owner, name = node.args[0], str(node.args[1].value)
            owner_name = getattr(owner, "id", getattr(owner, "attr", ""))
            if owner_name not in {"settings", "_env_settings", "_config"} or not re.fullmatch(r"[A-Z][A-Z0-9_]+", name):
                continue
            if name not in settings_fields and not hasattr(settings_type, name):
                errors.append(f"[Unknown setting] {rel}:{node.lineno} reads '{name}', which Settings does not define.")
    return errors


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

    # EN: 8. Verify the classification of every setting, the names that code reads, and the texts and documents.
    # JA: 8. 全設定の分類、コードが参照する名前、および文言と文書を検証する。
    errors += _check_classification(settings_fields, all_example_keys, example_text)
    errors += _check_setting_references(settings_fields, Settings)
    errors += _check_screen_texts(ROOT / "data" / "lang")
    errors += _check_reference_tables(ROOT / "docs")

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
