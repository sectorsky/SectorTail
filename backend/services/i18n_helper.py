# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Internationalization helper loading and resolving translated messages across backend services.
JA: バックエンドサービス全体で翻訳メッセージを読み込み解決する国際化（i18n）ヘルパー。
"""

from __future__ import annotations

import json
import logging
import os
from functools import lru_cache
from typing import Optional

logger = logging.getLogger(__name__)

_LANG_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "data", "lang"))
DEFAULT_LANG = "ja_JP"
FALLBACK_LANG = "en_US"


@lru_cache(maxsize=8)
def _load(lang: str) -> dict:
    path = os.path.join(_LANG_DIR, f"{lang}.json")
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, json.JSONDecodeError) as exc:
        logger.warning("i18n_helper: failed to load %s: %s", path, exc)
        return {}


def _lookup(data: dict, dotted: str) -> Optional[str]:
    node = data
    parts = dotted.split(".")
    i = 0
    while i < len(parts):
        if not isinstance(node, dict):
            return None
        remaining = ".".join(parts[i:])
        if remaining in node:
            node = node[remaining]
            i = len(parts)
            break
        if parts[i] in node:
            node = node[parts[i]]
            i += 1
        else:
            return None
    return node if isinstance(node, str) else None


def translate(key: str, lang: Optional[str] = None, **params) -> str:
    """dotted key を lang (既定: ja_JP → en_US フォールバック) で解決する。

    見つからない場合はキー文字列をそのまま返す (fail-visible)。
    {param} 形式のプレースホルダは params で埋め込める。
    """
    for candidate in (lang or DEFAULT_LANG, FALLBACK_LANG):
        text = _lookup(_load(candidate), key)
        if text:
            if params:
                try:
                    return text.format(**params)
                except (KeyError, IndexError, ValueError):
                    return text
            return text
    return key


def resolve_i18n_text(raw: Optional[str], lang: Optional[str] = None) -> str:
    """
    EN: Resolve 'i18n:<key>?k=v' notification/error tokens into localized text; pass plain text through unchanged.
    JA: 'i18n:<key>?k=v' 形式の識別子文字列をローカライズ済み文字列へ解決し、通常文字列はそのまま返す。
    """
    if not raw:
        return ""
    text = str(raw)
    if not text.startswith("i18n:"):
        return text
    from urllib.parse import parse_qsl

    body = text[5:]
    if "?" in body:
        key, qs = body.split("?", 1)
        params = dict(parse_qsl(qs, keep_blank_values=True))
    else:
        key, params = body, {}
    resolved = translate(key, lang, **params)
    if resolved != key:
        return resolved
    return text
