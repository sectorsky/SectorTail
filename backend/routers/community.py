# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Public read-only community router serving externally editable support/donation and contributors JSON data.
JA: 外出し JSON から寄付・支援情報および貢献者一覧を即時反映で配信する公開読み取り専用コミュニティルーター。
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from fastapi import APIRouter, HTTPException, Response

router = APIRouter()
logger = logging.getLogger(__name__)

_DATA_DIR = Path(__file__).resolve().parents[2] / "data"
_SUPPORT_FILE = "support.json"
_CONTRIBUTORS_FILE = "contributors.json"

_VALID_CONTRIBUTOR_CATEGORIES = frozenset({"sponsor", "issue"})

# EN: In-memory cache holding (mtime_ns, size, parsed_object) keyed by filename.
# JA: ファイル名をキーに (mtime_ns, size, 解析済みオブジェクト) を保持するキャッシュ。
_cache: dict[str, tuple[int, int, Any]] = {}


def _sanitize_external_url(raw: Any) -> str:
    """
    EN: Allow only well-formed http(s) URLs to prevent javascript: or data: URI injection.
    JA: javascript: や data: 等の危険な URI を防ぐため、妥当な http(s) URL のみを許可する。
    """
    if not isinstance(raw, str):
        return ""
    cleaned = raw.strip()
    if not cleaned:
        return ""
    try:
        parsed = urlsplit(cleaned)
    except ValueError:
        return ""
    if parsed.scheme.lower() not in {"http", "https"} or not parsed.netloc:
        return ""
    return cleaned


def _sanitize_avatar_url(raw: Any) -> str:
    """
    EN: Permit either safe http(s) image URLs or normalized local /images/... asset paths.
    JA: 安全な http(s) 画像 URL またはローカル静的資産パス (/images/...) のみを許可する。
    """
    if not isinstance(raw, str):
        return ""
    cleaned = raw.strip()
    if not cleaned:
        return ""
    if cleaned.startswith("/images/") and not cleaned.startswith("//") and ".." not in cleaned.split("/"):
        return cleaned
    return _sanitize_external_url(cleaned)


def _normalize_localized(raw: Any) -> dict[str, str]:
    """
    EN: Normalize either a plain string or a locale dictionary into a safe string mapping.
    JA: 単一文字列または言語コード辞書を安全な多言語マップへ正規化する。
    """
    if isinstance(raw, str):
        text = raw.strip()
        return {"en": text, "ja": text} if text else {}
    if isinstance(raw, dict):
        result: dict[str, str] = {}
        for key, val in raw.items():
            if isinstance(key, str) and isinstance(val, str) and val.strip():
                result[key.strip()] = val.strip()
        return result
    return {}


def _load_json_file(filename: str) -> dict[str, Any] | None:
    """
    EN: Load and cache a JSON object from data/ using mtime and file size for live edits.
    JA: mtime とサイズで変更を検知しながら data/ 配下の JSON オブジェクトを読み込みキャッシュする。
    """
    path = _DATA_DIR / filename
    if not path.is_file():
        _cache.pop(filename, None)
        return None
    st = path.stat()
    key = (st.st_mtime_ns, st.st_size)
    cached = _cache.get(filename)
    if cached is not None and (cached[0], cached[1]) == key:
        return cached[2]
    try:
        raw = path.read_bytes()
        if raw.startswith(b"\xef\xbb\xbf"):
            raw = raw[len(b"\xef\xbb\xbf") :]
        parsed = json.loads(raw.decode("utf-8"))
        if not isinstance(parsed, dict):
            raise ValueError("Top-level JSON value must be an object")
    except (OSError, UnicodeDecodeError, json.JSONDecodeError, ValueError):
        logger.error("Community data file is corrupted: %s", path)
        raise HTTPException(500, detail="i18n:community.data_corrupt") from None
    _cache[filename] = (key[0], key[1], parsed)
    return parsed


def _default_support_payload() -> dict[str, Any]:
    """
    EN: Return fallback support payload used when data/support.json is absent.
    JA: data/support.json が存在しない場合のフォールバック支援ページデータを返す。
    """
    return {
        "title": {"ja": "SectorTail の開発を支援する", "en": "Support SectorTail Development"},
        "subtitle": {
            "ja": "SectorTail は GPL-3.0-or-later のオープンソースソフトウェアとして無料で公開しています。",
            "en": "SectorTail is free, open-source software released under GPL-3.0-or-later.",
        },
        "intro": {},
        "channels": [
            {
                "id": "github-sponsors",
                "name": {"ja": "GitHub Sponsors", "en": "GitHub Sponsors"},
                "description": {
                    "ja": "GitHub Sponsors を通じて SectorTail の開発をご支援いただけます。",
                    "en": "Support SectorTail development directly through GitHub Sponsors.",
                },
                "url": "https://github.com/sponsors/sectorsky",
                "badge": {"ja": "公式スポンサー窓口", "en": "Official Sponsor Channel"},
                "primary": True,
            }
        ],
        "usage_items": [],
        "recognition_note": {},
    }


def _sanitize_support_payload(raw: dict[str, Any]) -> dict[str, Any]:
    """
    EN: Sanitize channels, URLs, and localized strings in data/support.json for frontend display.
    JA: data/support.json の支援チャネル・URL・多言語文言をフロントエンド表示向けに正規化する。
    """
    channels: list[dict[str, Any]] = []
    raw_channels = raw.get("channels")
    if isinstance(raw_channels, list):
        for idx, item in enumerate(raw_channels):
            if not isinstance(item, dict):
                continue
            url = _sanitize_external_url(item.get("url"))
            if not url:
                continue
            name = _normalize_localized(item.get("name"))
            if not name:
                continue
            channel_id = str(item.get("id") or f"channel-{idx + 1}").strip() or f"channel-{idx + 1}"
            channels.append(
                {
                    "id": channel_id,
                    "name": name,
                    "description": _normalize_localized(item.get("description")),
                    "url": url,
                    "badge": _normalize_localized(item.get("badge")),
                    "primary": bool(item.get("primary", False)),
                }
            )

    usage_items: list[dict[str, str]] = []
    raw_usage = raw.get("usage_items")
    if isinstance(raw_usage, list):
        for entry in raw_usage:
            loc = _normalize_localized(entry)
            if loc:
                usage_items.append(loc)

    return {
        "title": _normalize_localized(raw.get("title")),
        "subtitle": _normalize_localized(raw.get("subtitle")),
        "intro": _normalize_localized(raw.get("intro")),
        "channels": channels,
        "usage_items": usage_items,
        "recognition_note": _normalize_localized(raw.get("recognition_note")),
    }


def _sanitize_contributors_payload(raw: dict[str, Any]) -> dict[str, Any]:
    """
    EN: Sanitize contributor entries, optional avatars, categories, and profile URLs from data/contributors.json.
    JA: data/contributors.json の貢献者エントリ・任意アイコン・カテゴリ・外部 URL を安全に正規化する。
    """
    contributors: list[dict[str, Any]] = []
    raw_list = raw.get("contributors")
    if isinstance(raw_list, list):
        for idx, item in enumerate(raw_list):
            if not isinstance(item, dict):
                continue
            name = str(item.get("name") or "").strip()
            if not name:
                continue

            raw_cats = item.get("categories")
            if raw_cats is None and isinstance(item.get("category"), str):
                raw_cats = [item["category"]]
            categories: list[str] = []
            if isinstance(raw_cats, list):
                for cat in raw_cats:
                    c = str(cat or "").strip().lower()
                    if c == "both":
                        for both_cat in ("sponsor", "issue"):
                            if both_cat not in categories:
                                categories.append(both_cat)
                    elif c in _VALID_CONTRIBUTOR_CATEGORIES and c not in categories:
                        categories.append(c)
            if not categories:
                categories = ["sponsor"]

            entry_id = str(item.get("id") or f"contributor-{idx + 1}").strip() or f"contributor-{idx + 1}"
            contributors.append(
                {
                    "id": entry_id,
                    "name": name,
                    "avatar": _sanitize_avatar_url(item.get("avatar")),
                    "url": _sanitize_external_url(item.get("url")),
                    "categories": categories,
                    "note": _normalize_localized(item.get("note")),
                }
            )

    return {
        "title": _normalize_localized(raw.get("title")),
        "subtitle": _normalize_localized(raw.get("subtitle")),
        "privacy_note": _normalize_localized(raw.get("privacy_note")),
        "contributors": contributors,
    }


@router.get("/support")
async def get_support_info(response: Response):
    """
    EN: Return externally editable donation and sponsorship page configuration from data/support.json.
    JA: data/support.json から外出し編集可能な寄付・支援ページ設定を返す。
    """
    response.headers["Cache-Control"] = "no-store"
    raw = _load_json_file(_SUPPORT_FILE)
    if raw is None:
        return _default_support_payload()
    return _sanitize_support_payload(raw)


@router.get("/contributors")
async def get_contributors_info(response: Response):
    """
    EN: Return externally editable contributors and sponsors list from data/contributors.json.
    JA: data/contributors.json から外出し編集可能な貢献者・支援者一覧を返す。
    """
    response.headers["Cache-Control"] = "no-store"
    raw = _load_json_file(_CONTRIBUTORS_FILE)
    if raw is None:
        return {
            "title": {"ja": "貢献者・支援者の皆さま", "en": "Contributors & Sponsors"},
            "subtitle": {},
            "privacy_note": {},
            "contributors": [],
        }
    return _sanitize_contributors_payload(raw)
