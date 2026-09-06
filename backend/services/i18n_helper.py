"""バックエンド側で言語リソースを直接解決する簡易 i18n ヘルパー。

フロントエンドへ返すメッセージは従来通り 'i18n:' キー形式で返すのが基本だが、
Discord への送信文面など「バックエンド内で最終文字列が必要」な場合に、
data/lang/*.json から表示文字列を解決するために使用する。

辞書の構造はトップレベルがネスト dict、第 2 レベル以降は
"files.server_not_found" のようなドット入りフラットキーが混在するため、
ルックアップは「残り全体の完全一致 → 先頭 1 セグメントで降下」の順に試行する。

OS 依存処理なし (Windows / Ubuntu / Termux 共通)。
"""
from __future__ import annotations

import json
import logging
import os
from functools import lru_cache
from typing import Optional

logger = logging.getLogger(__name__)

_LANG_DIR = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "..", "data", "lang")
)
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
