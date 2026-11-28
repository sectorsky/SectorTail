# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Router for 64x64 item icon delivery, WebGL render specification, and client Write-Back caching.
JA: 64x64 アイテムアイコン配信、WebGL レンダースペック提供、およびクライアント Write-Back キャッシュルーター。
"""

from __future__ import annotations

import asyncio
import base64
import os
import re
import struct
import threading
from typing import Annotated, Any, Dict, List, Optional

from core.dependencies import DbSession
from core.logging import get_logger
from core.platform_utils import cpu_percent_safe
from core.security import require_server_permission
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from models import User
from pydantic import BaseModel, Field
from services.item_asset_service import ItemAssetService
from services.item_icon_queue import ItemIconQueue
from services.item_rendering.renderer import ItemIconRenderer, canonical_icon_render_hash

from routers.item_assets import _FALLBACK_PNG, _get_server, _validate_asset_token

logger = get_logger("app.player_item_icons")

router = APIRouter()

PLAYER_READ = "server.player.read"
_HASH_PATTERN = re.compile(r"^[a-zA-Z0-9_-]{1,64}$")
_MAX_BATCH_SIZE = 20
_MAX_ICON_BYTES = 50 * 1024  # 50KB limit per icon
_MAX_CACHED_ICONS_PER_SERVER = 5000


class ItemIconCacheItem(BaseModel):
    """
    EN: Single synthesized icon payload submitted by client WebGL renderer.
    JA: クライアント側 WebGL レンダラーから送信される単一の合成済みアイコンデータ。
    """

    render_hash: str = Field(..., max_length=64)
    png_base64: str


class ItemIconBatchCacheIn(BaseModel):
    """
    EN: Batch payload containing up to 20 synthesized item icons for Write-Back caching.
    JA: Write-Back キャッシュ用に最大 20 件の合成済みアイテムアイコンを含むバッチペイロード。
    """

    icons: List[ItemIconCacheItem] = Field(..., max_length=20)


@router.get("/{server_id}/players/item-icon/{namespace}/{item_name}")
@router.get("/{server_id}/item-icon/{namespace}/{item_name}")
async def get_player_item_icon(
    server_id: str,
    namespace: str,
    item_name: str,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission(PLAYER_READ))],
    hash: Optional[str] = Query(None, description="Optional client cache bust parameter (ignored for cache key)"),
    tint: Optional[str] = Query(None, description="Hex color tint override, e.g. #a06540"),
) -> Response:
    """
    EN: Stream cached 64x64 item icon to authorized users, generating on demand with canonical cache key.
    JA: 認可済みユーザーに対し、標準ハッシュをキーとしてキャッシュ済みまたは即時生成した 64x64 アイコンを配信する。
    """
    server = await _get_server(server_id, db)
    clean_item = item_name[:-4] if item_name.endswith(".png") else item_name
    _validate_asset_token(namespace, "namespace")
    _validate_asset_token(clean_item, "item_name")

    # EN: Always derive cache/queue key server-side from canonical item+tint parameters to prevent cache poisoning.
    # JA: キャッシュ汚染を防ぐため、クライアント指定の hash クエリは使わずサーバー側で標準ハッシュを導出する。
    _ = hash
    render_hash = canonical_icon_render_hash(namespace, clean_item, tint)

    # 1) Check disk cache
    cached_path = ItemIconQueue.get_cached_icon_path(server_id, render_hash)
    if os.path.isfile(cached_path):
        if os.path.getsize(cached_path) <= 120:
            # EN: Purge empty or corrupt legacy cached icon
            # JA: 空または破損した過去のキャッシュアイコンを破棄
            try:
                os.remove(cached_path)
            except OSError:
                pass
        else:
            try:
                with open(cached_path, "rb") as f:
                    data = f.read()
                return Response(
                    content=data,
                    media_type="image/png",
                    headers={"Cache-Control": "private, max-age=86400"},
                )
            except OSError:
                pass

    # 2) Inspect model complexity off the event loop
    model_res = await asyncio.to_thread(
        ItemAssetService.resolve_item_model, server.directory, server_id, namespace, clean_item
    )
    has_elements = len(model_res.elements) > 0

    cpu_load = cpu_percent_safe(interval=0.0)

    # 3) Render immediately if 2D or CPU utilization is below threshold (70%)
    render_threshold = max(ItemIconQueue.MAX_CPU_PERCENT, 70.0)
    if not has_elements or cpu_load < render_threshold:
        try:
            png_bytes = await asyncio.to_thread(
                ItemIconRenderer.render_to_png_bytes,
                server.directory,
                server_id,
                namespace,
                clean_item,
                tint=tint,
            )
            os.makedirs(os.path.dirname(cached_path), exist_ok=True)
            tmp_path = f"{cached_path}.tmp.{os.getpid()}.{threading.get_ident()}"
            with open(tmp_path, "wb") as f:
                f.write(png_bytes)
            os.replace(tmp_path, cached_path)
            return Response(
                content=png_bytes,
                media_type="image/png",
                headers={"Cache-Control": "private, max-age=86400"},
            )
        except Exception as exc:  # noqa: BLE001
            logger.debug("Immediate icon rendering failed: %s", exc)

    # 4) High CPU load with 3D model: enqueue background task and return provisional texture
    ItemIconQueue.enqueue(
        server.directory,
        server_id,
        namespace,
        clean_item,
        render_hash,
        tint=tint,
        priority=5,
    )

    # Serve primary texture if available
    provisional_bytes: Optional[bytes] = None
    if model_res.primary_texture:
        pt_ref = f"{model_res.primary_texture.namespace}:{model_res.primary_texture.texture_path}"
        provisional_bytes = await asyncio.to_thread(
            ItemAssetService.get_texture_bytes_by_ref,
            server.directory,
            server_id,
            pt_ref,
            namespace,
        )

    if not provisional_bytes:
        provisional_bytes = await asyncio.to_thread(
            ItemAssetService.get_item_texture_bytes,
            server.directory,
            server_id,
            namespace,
            clean_item,
        )

    return Response(
        content=provisional_bytes or _FALLBACK_PNG,
        media_type="image/png",
        headers={
            "Cache-Control": "no-cache",
            "X-Icon-Status": "provisional",
        },
    )


@router.get("/{server_id}/players/item-render-spec/{namespace}/{item_name}")
@router.get("/{server_id}/item-render-spec/{namespace}/{item_name}")
async def get_player_item_render_spec(
    server_id: str,
    namespace: str,
    item_name: str,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission(PLAYER_READ))],
) -> Dict[str, Any]:
    """
    EN: Provide full 3D geometry and Base64-encoded textures for client-side WebGL rendering.
    JA: クライアント側 WebGL 描画用に完全な 3D ジオメトリおよび Base64 テクスチャデータを提供する。
    """
    server = await _get_server(server_id, db)
    clean_item = item_name[:-5] if item_name.endswith(".json") else item_name
    _validate_asset_token(namespace, "namespace")
    _validate_asset_token(clean_item, "item_name")
    return await asyncio.to_thread(
        ItemAssetService.get_item_render_spec, server.directory, server_id, namespace, clean_item
    )


@router.post("/{server_id}/players/item-icon-cache")
@router.post("/{server_id}/item-icon-cache")
async def save_player_item_icon_cache(
    server_id: str,
    payload: ItemIconBatchCacheIn,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission(PLAYER_READ))],
) -> Dict[str, int]:
    """
    EN: Validate and store client-rendered 64x64 PNG icons into server cache (Write-Back mechanism).
    JA: クライアント描画の 64x64 PNG を検証しサーバー側キャッシュへ保存（Write-Back 機構）する。
    """
    await _get_server(server_id, db)

    if len(payload.icons) > _MAX_BATCH_SIZE:
        raise HTTPException(status_code=400, detail="i18n:item_icons.batch_too_large")

    saved_count = 0
    rejected_count = 0

    for item in payload.icons:
        # Validate hash format
        if not _HASH_PATTERN.match(item.render_hash):
            rejected_count += 1
            continue

        raw_b64 = item.png_base64
        if "base64," in raw_b64:
            raw_b64 = raw_b64.split("base64,", 1)[1]

        try:
            png_bytes = base64.b64decode(raw_b64)
        except Exception:  # noqa: BLE001
            rejected_count += 1
            continue

        # File size validation (<= 50KB)
        if len(png_bytes) == 0 or len(png_bytes) > _MAX_ICON_BYTES:
            rejected_count += 1
            continue

        # PNG signature validation
        if not png_bytes.startswith(b"\x89PNG\r\n\x1a\n") or len(png_bytes) < 24:
            rejected_count += 1
            continue

        # Check IHDR dimension (must be <= 64x64)
        if png_bytes[12:16] != b"IHDR":
            rejected_count += 1
            continue

        width, height = struct.unpack(">II", png_bytes[16:24])
        if width > 64 or height > 64 or width <= 0 or height <= 0:
            rejected_count += 1
            continue

        # Write to disk cache bounded by per-server icon cap
        try:
            cached_path = ItemIconQueue.get_cached_icon_path(server_id, item.render_hash)
            if not os.path.exists(cached_path):
                icons_dir = os.path.dirname(cached_path)
                try:
                    existing_count = sum(1 for entry in os.scandir(icons_dir) if entry.is_file())
                except OSError:
                    existing_count = 0
                if existing_count >= _MAX_CACHED_ICONS_PER_SERVER:
                    rejected_count += 1
                    continue
            tmp_path = f"{cached_path}.tmp.{os.getpid()}.{threading.get_ident()}"
            with open(tmp_path, "wb") as f:
                f.write(png_bytes)
            os.replace(tmp_path, cached_path)
            saved_count += 1
        except OSError as exc:
            logger.debug("Failed writing icon cache for %s: %s", item.render_hash, exc)
            rejected_count += 1

    return {"saved": saved_count, "rejected": rejected_count}
