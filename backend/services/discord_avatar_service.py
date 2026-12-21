# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Player UUID/XUID and 2D/3D avatar URL resolver supporting Java Edition (local cache + Mojang API)
    and Bedrock Edition (XUID, Floodgate UUID, GeyserMC skin texture lookup) with bounded TTL caches.
JA: Java 版（ローカルキャッシュ＋Mojang API）および統合版（XUID・Floodgate UUID・GeyserMC スキン照会）に対応し、
    上限付き TTL キャッシュと既定スキンフォールバックを備えたプレイヤー 2D/3D アバター解決サービス。
"""

from __future__ import annotations

import json
import re
import time
from collections import OrderedDict
from pathlib import Path
from typing import Optional

import httpx
from core.logging import get_logger

from services.bedrock_players import _read_bedrock_json_xuid_map, _xuid_to_floodgate_uuid

logger = get_logger(__name__)

# EN: Default avatar URL templates using mc-heads.net (supports Java UUID/name and 64-hex skin texture IDs).
# JA: Java UUID/ユーザー名および 64 桁テクスチャ ID に対応する mc-heads.net 既定アバター URL テンプレート。
AVATAR_2D_URL_TEMPLATE = "https://mc-heads.net/avatar/{identifier}/128"
AVATAR_3D_URL_TEMPLATE = "https://mc-heads.net/head/{identifier}/128"
DEFAULT_FALLBACK_AVATAR_ID = "MHF_Steve"

MOJANG_PROFILE_URL = "https://api.mojang.com/users/profiles/minecraft/{username}"
GEYSER_SKIN_URL = "https://api.geysermc.org/v2/skin/{xuid}"

_HTTP_TIMEOUT_SECONDS = 2.5
_MAX_CACHE_ENTRIES = 512
_POSITIVE_TTL_SECONDS = 6 * 60 * 60
_NEGATIVE_TTL_SECONDS = 30 * 60

_JAVA_NAME_RE = re.compile(r"^[A-Za-z0-9_]{1,16}$")
_HEX_UUID_RE = re.compile(r"^[0-9a-fA-F]{32}$")
_TEXTURE_ID_RE = re.compile(r"^[0-9a-fA-F]{32,64}$")

_mojang_uuid_cache: OrderedDict[str, tuple[str, float]] = OrderedDict()
_geyser_texture_cache: OrderedDict[str, tuple[str, float]] = OrderedDict()


def clear_avatar_caches() -> None:
    """
    EN: Clear in-memory positive and negative lookup caches for player UUID and Bedrock skin textures.
    JA: プレイヤー UUID および Bedrock スキンテクスチャのインメモリ TTL キャッシュを全消去する。
    """
    _mojang_uuid_cache.clear()
    _geyser_texture_cache.clear()


def _cache_get(cache: OrderedDict[str, tuple[str, float]], key: str) -> Optional[str]:
    entry = cache.get(key)
    if entry is None:
        return None
    value, expires_at = entry
    if time.monotonic() >= expires_at:
        cache.pop(key, None)
        return None
    cache.move_to_end(key)
    return value


def _cache_set(cache: OrderedDict[str, tuple[str, float]], key: str, value: str) -> None:
    ttl = _POSITIVE_TTL_SECONDS if value else _NEGATIVE_TTL_SECONDS
    cache[key] = (value, time.monotonic() + ttl)
    cache.move_to_end(key)
    while len(cache) > _MAX_CACHE_ENTRIES:
        cache.popitem(last=False)


def _normalize_uuid_pair(raw_uuid: str) -> tuple[str, str]:
    """
    EN: Return (hyphenated_uuid, undashed_hex_uuid) for a valid 32-hex UUID string, or ("", "").
    JA: 有効な 32 桁 hex UUID から（ハイフンあり UUID, ハイフンなし 32 桁 hex）の組を返す。
    """
    cleaned = str(raw_uuid or "").strip().replace("-", "").lower()
    if not _HEX_UUID_RE.fullmatch(cleaned):
        return "", ""
    hyphenated = f"{cleaned[0:8]}-{cleaned[8:12]}-{cleaned[12:16]}-{cleaned[16:20]}-{cleaned[20:32]}"
    return hyphenated, cleaned


def build_avatar_urls(identifier: str) -> tuple[str, str]:
    """
    EN: Build 2D flat face and 3D isometric head avatar URLs for a validated identifier.
    JA: 検証済み識別子から 2D 平面アイコンおよび 3D キューブ型アイコンの URL を生成する。
    """
    safe_id = str(identifier or "").strip() or DEFAULT_FALLBACK_AVATAR_ID
    return (
        AVATAR_2D_URL_TEMPLATE.format(identifier=safe_id),
        AVATAR_3D_URL_TEMPLATE.format(identifier=safe_id),
    )


def _lookup_local_java_uuid(server_dir: str, player_name: str) -> tuple[str, str]:
    """
    EN: Look up a Java Edition UUID from local usercache.json, whitelist.json, or ops.json without network access.
    JA: ネットワーク通信を行わず、ローカルの usercache.json / whitelist.json / ops.json から Java UUID を探索する。
    """
    if not server_dir or not player_name:
        return "", ""
    target_lower = player_name.lower()
    srv_path = Path(server_dir)
    for fname in ("usercache.json", "whitelist.json", "ops.json"):
        fpath = srv_path / fname
        if not fpath.is_file():
            continue
        try:
            payload = json.loads(fpath.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if not isinstance(payload, list):
            continue
        for entry in payload:
            if not isinstance(entry, dict):
                continue
            name = str(entry.get("name") or "").strip()
            if name.lower() != target_lower:
                continue
            raw_uuid = str(entry.get("uuid") or entry.get("id") or "")
            hyph, undashed = _normalize_uuid_pair(raw_uuid)
            if hyph:
                return hyph, undashed
    return "", ""


async def _fetch_mojang_uuid(player_name: str, client: Optional[httpx.AsyncClient]) -> tuple[str, str]:
    if not _JAVA_NAME_RE.fullmatch(player_name):
        return "", ""
    cache_key = player_name.lower()
    cached = _cache_get(_mojang_uuid_cache, cache_key)
    if cached is not None:
        return _normalize_uuid_pair(cached)

    url = MOJANG_PROFILE_URL.format(username=player_name)
    undashed_result = ""
    try:
        if client is not None:
            resp = await client.get(url, timeout=_HTTP_TIMEOUT_SECONDS)
        else:
            async with httpx.AsyncClient(timeout=_HTTP_TIMEOUT_SECONDS, follow_redirects=False) as owned:
                resp = await owned.get(url)
        if resp.status_code == 200:
            data = resp.json()
            if isinstance(data, dict):
                _, undashed_result = _normalize_uuid_pair(str(data.get("id") or ""))
    except Exception as exc:  # noqa: BLE001
        logger.debug("Mojang UUID lookup skipped for %s: %s", player_name, str(exc))

    _cache_set(_mojang_uuid_cache, cache_key, undashed_result)
    return _normalize_uuid_pair(undashed_result)


async def _fetch_geyser_texture_id(xuid: str, client: Optional[httpx.AsyncClient]) -> str:
    clean_xuid = str(xuid or "").strip()
    if not clean_xuid.isdigit():
        return ""
    cached = _cache_get(_geyser_texture_cache, clean_xuid)
    if cached is not None:
        return cached

    url = GEYSER_SKIN_URL.format(xuid=clean_xuid)
    texture_id = ""
    try:
        if client is not None:
            resp = await client.get(url, timeout=_HTTP_TIMEOUT_SECONDS)
        else:
            async with httpx.AsyncClient(timeout=_HTTP_TIMEOUT_SECONDS, follow_redirects=False) as owned:
                resp = await owned.get(url)
        if resp.status_code == 200:
            data = resp.json()
            if isinstance(data, dict):
                cand = str(data.get("texture_id") or "").strip().lower()
                if _TEXTURE_ID_RE.fullmatch(cand):
                    texture_id = cand
    except Exception as exc:  # noqa: BLE001
        logger.debug("GeyserMC skin lookup skipped for xuid=%s: %s", clean_xuid, str(exc))

    _cache_set(_geyser_texture_cache, clean_xuid, texture_id)
    return texture_id


async def resolve_player_identity_and_avatars(
    *,
    player_name: str,
    server_dir: str = "",
    server_type: str = "vanilla",
    xuid: str = "",
    uuid_hint: str = "",
    edition_hint: str = "",
    http_client: Optional[httpx.AsyncClient] = None,
    allow_network: bool = True,
) -> dict[str, str]:
    """
    EN: Resolve player UUID, Bedrock XUID, edition label, and 2D/3D avatar URLs without raising on upstream errors.
    JA: 上流通信障害時にも例外を送出せず、プレイヤーの UUID・XUID・エディション・2D/3D アバター URL を解決する。
    """
    clean_name = str(player_name or "").strip()
    if not clean_name:
        return {
            "player": "",
            "player_uuid": "",
            "player_xuid": "",
            "player_edition": "",
            "player_avatar_2d_url": "",
            "player_avatar_3d_url": "",
        }

    eff_xuid = str(xuid or "").strip()
    if eff_xuid and not eff_xuid.isdigit():
        eff_xuid = ""
    ed_lower = str(edition_hint or "").strip().lower()
    stype_lower = str(server_type or "vanilla").strip().lower()
    is_bedrock = ed_lower == "bedrock" or stype_lower == "bedrock" or bool(eff_xuid)

    if is_bedrock:
        if not eff_xuid and server_dir:
            xuid_map = _read_bedrock_json_xuid_map(server_dir)
            cand_xuid = xuid_map.get(clean_name.lower(), "")
            if cand_xuid.isdigit():
                eff_xuid = cand_xuid
        floodgate_uuid = _xuid_to_floodgate_uuid(eff_xuid) or ""
        texture_id = ""
        if eff_xuid and allow_network:
            texture_id = await _fetch_geyser_texture_id(eff_xuid, http_client)
        avatar_id = texture_id or DEFAULT_FALLBACK_AVATAR_ID
        avatar_2d, avatar_3d = build_avatar_urls(avatar_id)
        return {
            "player": clean_name,
            "player_uuid": floodgate_uuid,
            "player_xuid": eff_xuid,
            "player_edition": "Bedrock",
            "player_avatar_2d_url": avatar_2d,
            "player_avatar_3d_url": avatar_3d,
        }

    hyph_uuid, undashed_uuid = _normalize_uuid_pair(uuid_hint)
    if not hyph_uuid and server_dir:
        hyph_uuid, undashed_uuid = _lookup_local_java_uuid(server_dir, clean_name)
    if not hyph_uuid and allow_network:
        hyph_uuid, undashed_uuid = await _fetch_mojang_uuid(clean_name, http_client)

    if undashed_uuid:
        avatar_id = undashed_uuid
    elif _JAVA_NAME_RE.fullmatch(clean_name):
        avatar_id = clean_name
    else:
        avatar_id = DEFAULT_FALLBACK_AVATAR_ID
    avatar_2d, avatar_3d = build_avatar_urls(avatar_id)
    return {
        "player": clean_name,
        "player_uuid": hyph_uuid,
        "player_xuid": "",
        "player_edition": "Java",
        "player_avatar_2d_url": avatar_2d,
        "player_avatar_3d_url": avatar_3d,
    }
