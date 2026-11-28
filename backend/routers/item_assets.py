# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Router for Minecraft item texture streaming, model retrieval, and localization dictionaries.
JA: Minecraft アイテムテクスチャ配信、モデルデータ取得、および多言語辞書取得ルーター。
"""

from __future__ import annotations

import os
import struct
import zlib
from typing import Annotated, Any, Dict, Optional

from core.dependencies import DbSession
from core.logging import get_logger
from core.security import require_server_permission
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from models import MinecraftServer, User
from services.item_asset_service import ItemAssetService
from sqlalchemy import select

logger = get_logger("app.item_assets")

router = APIRouter()

# EN: Required permission key for inspecting player inventory assets.
# JA: プレイヤーインベントリアセット閲覧に必要な権限キー。
PLAYER_READ = "server.player.read"


def _generate_fallback_png() -> bytes:
    """
    EN: Generate a minimal 16x16 RGBA missing-texture checkerboard PNG in pure Python.
    JA: 外部ライブラリ非依存の純粋な Python で 16x16 RGBA 欠落テクスチャ市松模様 PNG を生成する。
    """
    width, height = 16, 16
    raw = bytearray()
    for y in range(height):
        raw.append(0)  # Filter type None
        for x in range(width):
            is_magenta = ((x // 4) + (y // 4)) % 2 == 0
            if is_magenta:
                raw.extend([216, 80, 216, 255])
            else:
                raw.extend([128, 32, 128, 255])

    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    idat = zlib.compress(bytes(raw))
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", idat) + chunk(b"IEND", b"")


_FALLBACK_PNG = _generate_fallback_png()


async def _get_server(server_id: str, db: DbSession) -> MinecraftServer:
    """
    EN: Fetch Minecraft server entity by ID or raise 404 HTTPException.
    JA: サーバー ID からサーバーエンティティを取得し、存在しない場合は 404 例外を送出する。
    """
    _validate_asset_token(server_id, "server_id")
    result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    server = result.scalar_one_or_none()
    if not server:
        raise HTTPException(status_code=404, detail="i18n:api.servers.not_found")
    return server


def _validate_asset_token(value: str, label: str = "token") -> str:
    """
    EN: Reject traversal segments, directory separators, and control bytes in asset identifiers.
    JA: アセット識別子に含まれるトラバーサル記号、ディレクトリ区切り、制御文字を拒否する。
    """
    cleaned = (value or "").strip()
    if (
        not cleaned
        or cleaned in (".", "..")
        or "/" in cleaned
        or "\\" in cleaned
        or ".." in cleaned
        or "\x00" in cleaned
        or len(cleaned) > 128
    ):
        raise HTTPException(status_code=400, detail="i18n:api.files.invalid_path")
    return cleaned


@router.get("/items/{server_id}/{namespace}/{item_id}")
@router.get("/items/{server_id}/{namespace}/{item_id}.png")
async def get_item_texture(
    server_id: str,
    namespace: str,
    item_id: str,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission(PLAYER_READ))],
) -> Response:
    """
    EN: Stream raw PNG texture bytes from local archives to authorized users, falling back to generated missing texture.
    JA: 認可済みユーザーに対しローカルアーカイブから生の PNG テクスチャバイナリを配信し、未存在時は欠落テクスチャを返す。
    """
    server = await _get_server(server_id, db)
    clean_id = item_id[:-4] if item_id.endswith(".png") else item_id
    _validate_asset_token(namespace, "namespace")
    _validate_asset_token(clean_id, "item_id")

    texture_bytes = ItemAssetService.get_item_texture_bytes(server.directory, server_id, namespace, clean_id)

    if texture_bytes:
        return Response(
            content=texture_bytes,
            media_type="image/png",
            headers={"Cache-Control": "private, max-age=86400"},
        )

    return Response(
        content=_FALLBACK_PNG,
        media_type="image/png",
        headers={"Cache-Control": "private, max-age=3600"},
    )


@router.get("/models/{server_id}/{namespace}/{item_id}")
async def get_item_model(
    server_id: str,
    namespace: str,
    item_id: str,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission(PLAYER_READ))],
) -> Dict[str, Any]:
    """
    EN: Resolve and return unified 3D element and texture definition for an item stack.
    JA: アイテムスタックに対する統合 3D エレメントおよびテクスチャ定義を解決して返却する。
    """
    server = await _get_server(server_id, db)
    clean_id = item_id[:-5] if item_id.endswith(".json") else item_id
    _validate_asset_token(namespace, "namespace")
    _validate_asset_token(clean_id, "item_id")

    result = ItemAssetService.resolve_item_model(server.directory, server_id, namespace, clean_id)
    return result.to_dict()


@router.get("/translations/{server_id}")
async def get_translations(
    server_id: str,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission(PLAYER_READ))],
    key: Optional[str] = Query(None, description="Exact translation key"),
    lang: str = Query("ja_JP", description="Language locale code"),
    prefix: Optional[str] = Query(None, description="Optional key prefix search"),
) -> Dict[str, Any]:
    """
    EN: Query translated item names or enchantment strings from server-scoped SQLite dictionary.
    JA: サーバー別 SQLite 辞書からアイテム名称やエンチャント文字列の翻訳データを照会する。
    """
    server = await _get_server(server_id, db)
    if key:
        val = ItemAssetService.translate_key(server.directory, server_id, key, lang)
        return {"key": key, "lang": lang, "translation": val}

    # Query by prefix if requested
    import sqlite3

    db_path = ItemAssetService.get_db_path(server_id)
    clean_locale = (lang or "ja_jp").lower().replace("-", "_")
    results: Dict[str, str] = {}

    if os.path.exists(db_path):
        with sqlite3.connect(db_path) as conn:
            cursor = conn.cursor()
            if prefix:
                cursor.execute(
                    "SELECT translation_key, value FROM translations WHERE locale = ? AND translation_key LIKE ? LIMIT 500",
                    (clean_locale, f"{prefix}%"),
                )
            else:
                cursor.execute(
                    "SELECT translation_key, value FROM translations WHERE locale = ? LIMIT 500",
                    (clean_locale,),
                )
            for row in cursor.fetchall():
                results[row[0]] = row[1]

    return {"lang": lang, "count": len(results), "translations": results}


@router.post("/scan/{server_id}")
async def scan_server_assets(
    server_id: str,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission(PLAYER_READ))],
    force: bool = Query(False, description="Force re-scan regardless of mtime"),
) -> Dict[str, Any]:
    """
    EN: Manually trigger incremental or full scanning of archives within server directory.
    JA: サーバーディレクトリ内のアーカイブに対する差分または完全スキャンを手動トリガーする。
    """
    server = await _get_server(server_id, db)
    stats = ItemAssetService.scan_server_assets(server.directory, server_id, force=force)
    return {"server_id": server_id, "stats": stats}
