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
from urllib.parse import quote, urlparse

import httpx
from core.logging import get_logger

from services.bedrock_players import (
    _read_bedrock_json_xuid_map,
    _xuid_to_floodgate_uuid,
    lookup_recent_bedrock_xuid_from_logs,
)

logger = get_logger(__name__)

# EN: Default avatar URL templates using mc-heads.net (supports Java UUID/name and 64-hex skin texture IDs).
# JA: Java UUID/ユーザー名および 64 桁テクスチャ ID に対応する mc-heads.net 既定アバター URL テンプレート。
AVATAR_2D_URL_TEMPLATE = "https://mc-heads.net/avatar/{identifier}/128"
AVATAR_3D_URL_TEMPLATE = "https://mc-heads.net/head/{identifier}/128"
DEFAULT_FALLBACK_AVATAR_ID = "MHF_Steve"

MOJANG_PROFILE_URL = "https://api.mojang.com/users/profiles/minecraft/{username}"
GEYSER_SKIN_URL = "https://api.geysermc.org/v2/skin/{xuid}"
GEYSER_XUID_URL = "https://api.geysermc.org/v2/xbox/xuid/{gamertag}"
MCPROFILE_XUID_URL = "https://mcprofile.io/api/v1/bedrock/xuid/{xuid}"
MCPROFILE_GAMERTAG_URL = "https://mcprofile.io/api/v1/bedrock/gamertag/{gamertag}"
MCAPI_BEDROCK_UUID_URL = "https://mc-api.io/uuid/{gamertag}/BEDROCK"
MCAPI_RENDER_2D_URL = "https://mc-api.io/render/FACE/{xuid}?size=128"
MCAPI_RENDER_3D_URL = "https://mc-api.io/render/HEAD/{xuid}?size=128"

_ALLOWED_EXTERNAL_AVATAR_HOSTS = frozenset(
    {
        "mc-heads.net",
        "images-eds-ssl.xboxlive.com",
        "avatar-ssl.xboxlive.com",
        "mc-api.io",
        "api.geysermc.org",
    }
)
_BEDROCK_PROXY_TYPES = frozenset({"bedrock", "waterdogpe", "geyser_standalone", "bedrock_connect"})

_HTTP_TIMEOUT_SECONDS = 2.5
_MAX_CACHE_ENTRIES = 512
_POSITIVE_TTL_SECONDS = 6 * 60 * 60
_NEGATIVE_TTL_SECONDS = 30 * 60

_JAVA_NAME_RE = re.compile(r"^[A-Za-z0-9_]{1,16}$")
_HEX_UUID_RE = re.compile(r"^[0-9a-fA-F]{32}$")
_TEXTURE_ID_RE = re.compile(r"^[0-9a-fA-F]{32,64}$")

_mojang_uuid_cache: OrderedDict[str, tuple[str, float]] = OrderedDict()
_geyser_texture_cache: OrderedDict[str, tuple[str, float]] = OrderedDict()
_bedrock_xuid_cache: OrderedDict[str, tuple[str, float]] = OrderedDict()
_bedrock_secondary_avatar_cache: OrderedDict[str, tuple[str, float]] = OrderedDict()


def clear_avatar_caches() -> None:
    """
    EN: Clear in-memory positive and negative lookup caches for player UUID and Bedrock skin/XUID lookups.
    JA: プレイヤー UUID・Bedrock XUID およびスキンテクスチャのインメモリ TTL キャッシュを全消去する。
    """
    _mojang_uuid_cache.clear()
    _geyser_texture_cache.clear()
    _bedrock_xuid_cache.clear()
    _bedrock_secondary_avatar_cache.clear()


def _is_allowed_avatar_url(raw_url: str) -> bool:
    cand = str(raw_url or "").strip()
    if not cand or any(ch.isspace() or ord(ch) < 32 for ch in cand):
        return False
    parsed = urlparse(cand)
    host = (parsed.hostname or "").lower()
    return parsed.scheme == "https" and host in _ALLOWED_EXTERNAL_AVATAR_HOSTS


def _floodgate_uuid_to_xuid(raw_uuid: str) -> str:
    _, undashed = _normalize_uuid_pair(raw_uuid)
    if not undashed or not undashed.startswith("0000000000000000"):
        return ""
    xuid_num = int(undashed[16:], 16)
    return str(xuid_num) if xuid_num > 0 else ""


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


async def _http_get(url: str, client: Optional[httpx.AsyncClient]) -> Optional[httpx.Response]:
    if client is not None:
        return await client.get(url, timeout=_HTTP_TIMEOUT_SECONDS)
    async with httpx.AsyncClient(timeout=_HTTP_TIMEOUT_SECONDS, follow_redirects=False) as owned:
        return await owned.get(url)


async def _fetch_bedrock_xuid(player_name: str, client: Optional[httpx.AsyncClient]) -> str:
    clean_name = str(player_name or "").strip().lstrip(".")
    if not clean_name:
        return ""
    cache_key = clean_name.lower()
    cached = _cache_get(_bedrock_xuid_cache, cache_key)
    if cached is not None:
        return cached

    encoded = quote(clean_name, safe="")
    found = ""
    for url in (GEYSER_XUID_URL.format(gamertag=encoded), MCAPI_BEDROCK_UUID_URL.format(gamertag=encoded)):
        try:
            resp = await _http_get(url, client)
            if resp is not None and resp.status_code == 200:
                data = resp.json()
                if isinstance(data, dict):
                    cand = str(data.get("xuid") or "").strip()
                    if cand.isdigit() and cand != "0":
                        found = cand
                        break
        except Exception as exc:  # noqa: BLE001
            logger.debug("Bedrock XUID lookup skipped for %s (%s): %s", clean_name, url, str(exc))

    _cache_set(_bedrock_xuid_cache, cache_key, found)
    return found


async def _fetch_bedrock_secondary_avatars(
    xuid: str,
    gamertag: str,
    client: Optional[httpx.AsyncClient],
) -> tuple[str, str]:
    """
    EN: Secondary Bedrock avatar fallback for pure BDS players absent from GeyserMC Skin API.
        Accepts texture hashes, allowlisted HTTPS gamerpics, or image-verified mc-api.io renders.
    JA: GeyserMC スキン API 未登録の純粋 BDS プレイヤー向けセカンダリアバター解決。
        テクスチャ ID・許可ホスト検証済み HTTPS アイコン・画像応答確認済み mc-api.io のみ採用する。
    """
    clean_xuid = str(xuid or "").strip()
    clean_tag = str(gamertag or "").strip().lstrip(".")
    cache_key = f"x:{clean_xuid}" if clean_xuid.isdigit() else f"n:{clean_tag.lower()}"
    if cache_key in ("x:", "n:"):
        return "", ""

    cached = _cache_get(_bedrock_secondary_avatar_cache, cache_key)
    if cached is not None:
        if not cached:
            return "", ""
        parts = cached.split("|", 1)
        if len(parts) == 2:
            return parts[0], parts[1]
        return "", ""

    pair_2d, pair_3d = "", ""
    profile_url = (
        MCPROFILE_XUID_URL.format(xuid=clean_xuid)
        if clean_xuid.isdigit()
        else MCPROFILE_GAMERTAG_URL.format(gamertag=quote(clean_tag, safe=""))
    )
    try:
        resp = await _http_get(profile_url, client)
        if resp is not None and resp.status_code == 200:
            data = resp.json()
            if isinstance(data, dict):
                skin_obj = data.get("skin") if isinstance(data.get("skin"), dict) else {}
                raw_tex = str(
                    data.get("textureid")
                    or data.get("texture_id")
                    or skin_obj.get("textureid")
                    or skin_obj.get("texture_id")
                    or ""
                ).strip().lower()
                if _TEXTURE_ID_RE.fullmatch(raw_tex):
                    pair_2d, pair_3d = build_avatar_urls(raw_tex)
                else:
                    icon_url = str(data.get("icon") or "").strip()
                    if _is_allowed_avatar_url(icon_url):
                        pair_2d = icon_url
                        pair_3d = icon_url
    except Exception as exc:  # noqa: BLE001
        logger.debug("Secondary mcprofile lookup skipped (%s): %s", cache_key, str(exc))

    if not pair_2d and clean_xuid.isdigit():
        probe_2d = MCAPI_RENDER_2D_URL.format(xuid=clean_xuid)
        probe_3d = MCAPI_RENDER_3D_URL.format(xuid=clean_xuid)
        try:
            resp_img = await _http_get(probe_2d, client)
            ctype = str((resp_img.headers.get("content-type") if resp_img is not None else "") or "").lower()
            if (
                resp_img is not None
                and resp_img.status_code == 200
                and ctype.startswith("image/")
                and _is_allowed_avatar_url(probe_2d)
                and _is_allowed_avatar_url(probe_3d)
            ):
                pair_2d, pair_3d = probe_2d, probe_3d
        except Exception as exc:  # noqa: BLE001
            logger.debug("Secondary mc-api render probe skipped (%s): %s", clean_xuid, str(exc))

    _cache_set(_bedrock_secondary_avatar_cache, cache_key, f"{pair_2d}|{pair_3d}" if pair_2d else "")
    return pair_2d, pair_3d


async def resolve_player_identity_and_avatars(
    *,
    player_name: str,
    server_dir: str = "",
    server_id: str = "",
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
    if eff_xuid and (eff_xuid == "0" or not eff_xuid.isdigit()):
        eff_xuid = ""
    eff_uuid_hint = str(uuid_hint or "").strip()
    eff_ed_hint = str(edition_hint or "").strip()

    if server_id:
        try:
            from services.automation_engine.state_tracker import AutomationStateTracker

            ident = AutomationStateTracker.instance().get_player_identity(server_id, clean_name)
            if not eff_xuid and ident.get("xuid"):
                eff_xuid = ident["xuid"]
            if not eff_uuid_hint and ident.get("uuid"):
                eff_uuid_hint = ident["uuid"]
            if not eff_ed_hint and ident.get("edition"):
                eff_ed_hint = ident["edition"]
        except Exception:  # noqa: BLE001
            pass

    if not eff_xuid and eff_uuid_hint:
        derived_xuid = _floodgate_uuid_to_xuid(eff_uuid_hint)
        if derived_xuid:
            eff_xuid = derived_xuid

    ed_lower = eff_ed_hint.lower()
    stype_lower = str(server_type or "vanilla").strip().lower()
    is_bedrock = (
        ed_lower == "bedrock"
        or stype_lower in _BEDROCK_PROXY_TYPES
        or bool(eff_xuid)
        or bool(_floodgate_uuid_to_xuid(eff_uuid_hint))
    )

    if is_bedrock:
        if not eff_xuid and server_dir:
            xuid_map = _read_bedrock_json_xuid_map(server_dir)
            cand_xuid = xuid_map.get(clean_name.lower(), "")
            if cand_xuid.isdigit() and cand_xuid != "0":
                eff_xuid = cand_xuid
        if not eff_xuid and (server_dir or server_id):
            eff_xuid = lookup_recent_bedrock_xuid_from_logs(server_dir, clean_name, server_id=server_id or None)
        if not eff_xuid and allow_network:
            eff_xuid = await _fetch_bedrock_xuid(clean_name, http_client)

        floodgate_uuid = _xuid_to_floodgate_uuid(eff_xuid) or ""
        avatar_2d, avatar_3d = "", ""
        if eff_xuid and allow_network:
            texture_id = await _fetch_geyser_texture_id(eff_xuid, http_client)
            if texture_id:
                avatar_2d, avatar_3d = build_avatar_urls(texture_id)
        if not avatar_2d and allow_network:
            avatar_2d, avatar_3d = await _fetch_bedrock_secondary_avatars(eff_xuid, clean_name, http_client)
        if not avatar_2d:
            avatar_2d, avatar_3d = build_avatar_urls(DEFAULT_FALLBACK_AVATAR_ID)
        return {
            "player": clean_name,
            "player_uuid": floodgate_uuid,
            "player_xuid": eff_xuid,
            "player_edition": "Bedrock",
            "player_avatar_2d_url": avatar_2d,
            "player_avatar_3d_url": avatar_3d,
        }

    hyph_uuid, undashed_uuid = _normalize_uuid_pair(eff_uuid_hint)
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
