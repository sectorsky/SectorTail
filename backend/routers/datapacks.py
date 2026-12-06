# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Router for Minecraft world datapack management, Modrinth Data Pack search/install, and live console reload.
JA: Minecraft ワールドのデータパック管理・Modrinth Data Pack 検索/導入・稼働中コンソール反映ルーター。
"""

from __future__ import annotations

import os
import re
import tempfile
from pathlib import Path
from typing import Annotated, Optional

import httpx
from core.dependencies import DbSession
from core.i18n_helper import _i18n_param
from core.logging import get_logger
from core.security import require_server_permission
from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, UploadFile, status
from models import MinecraftServer, User
from schemas_datapacks import (
    DatapackInstallRequest,
    DatapackListOut,
    DatapackLiveApplyRequest,
    DatapackToggleRequest,
)
from services import alert_events as _alertevt
from services import audit_service, datapack_service
from services.audit_service import AuditAction
from services.minecraft import MinecraftManager
from services.mod_download_guard import stream_mod_download, validate_mod_download_url
from services.path_safety import UnsafePathError, ensure_no_symlink_ancestors, resolve_within
from sqlalchemy import select

router = APIRouter()
logger = get_logger(__name__)

MODRINTH_API = "https://api.modrinth.com/v2"
_MODRINTH_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
_SAFE_ZIP_NAME_RE = re.compile(r"[^A-Za-z0-9_.+() -]+")


def _http_err(status_code: int, exc: Exception, fallback_key: str) -> HTTPException:
    msg = str(exc)
    detail = msg if msg.startswith("i18n:") else f"i18n:{fallback_key}"
    return HTTPException(status_code=status_code, detail=detail)


async def _get_server_or_404(db: DbSession, server_id: str) -> MinecraftServer:
    result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    server = result.scalar_one_or_none()
    if server is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="i18n:api.files.server_not_found")
    return server


def _is_server_running(server_id: str, server: MinecraftServer) -> bool:
    proc = MinecraftManager.get(server_id)
    if proc is not None:
        return getattr(proc, "status", "") == "running"
    return getattr(server, "status", "") == "running"


def _normalize_zip_filename(raw_name: str) -> str:
    base = os.path.basename(str(raw_name or "").replace("\\", "/")).strip()
    if not base or base in {".", ".."} or "\x00" in base:
        raise ValueError("i18n:api.datapacks.invalid_name")
    cleaned = _SAFE_ZIP_NAME_RE.sub("_", base).strip()
    if not cleaned.lower().endswith(".zip"):
        cleaned = f"{cleaned}.zip"
    return datapack_service.sanitize_datapack_entry_name(cleaned)


@router.get("/{server_id}/datapacks", response_model=DatapackListOut)
async def list_server_datapacks(
    *,
    server_id: str,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.file.read"))],
):
    """
    EN: List datapack archives and unpacked datapacks inside the server's active world directory.
    JA: サーバーの対象ワールドディレクトリ配下に存在するデータパック一覧を返す。
    """
    server = await _get_server_or_404(db, server_id)
    try:
        listing = datapack_service.list_datapacks(server)
    except (ValueError, UnsafePathError) as exc:
        raise _http_err(status.HTTP_400_BAD_REQUEST, exc, "api.datapacks.invalid_level_name") from None
    return DatapackListOut(
        **listing,
        server_running=_is_server_running(server_id, server),
    )


@router.post("/{server_id}/datapacks/upload")
async def upload_server_datapack(
    *,
    server_id: str,
    request: Request,
    file: UploadFile = File(...),  # noqa: B008
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.file.write"))],
):
    """
    EN: Upload and validate a .zip datapack archive into the active world's datapacks folder.
    JA: .zip 形式のデータパックアーカイブを安全性・pack.mcmeta 検証後にワールドの datapacks フォルダへ保存する。
    """
    server = await _get_server_or_404(db, server_id)
    supported, _ = datapack_service.is_datapacks_supported(getattr(server, "server_type", ""))
    if not supported:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="i18n:api.datapacks.unsupported_server_type")

    raw_fname = os.path.basename((file.filename or "").replace("\\", "/")).strip()
    if not raw_fname.lower().endswith(".zip"):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="i18n:api.datapacks.zip_only")

    try:
        clean_fname = _normalize_zip_filename(raw_fname)
        _, dp_dir = datapack_service.resolve_datapacks_dir(server)
        dp_dir.mkdir(parents=True, exist_ok=True)
        server_dir = Path(server.directory).resolve()
        ensure_no_symlink_ancestors(server_dir, dp_dir)
        dest_path = resolve_within(dp_dir, clean_fname)
        if dest_path.is_symlink():
            raise UnsafePathError("symlink destination rejected")
    except (ValueError, UnsafePathError) as exc:
        raise _http_err(status.HTTP_400_BAD_REQUEST, exc, "api.datapacks.invalid_name") from None

    tmp_path: str | None = None
    total_read = 0
    try:
        with tempfile.NamedTemporaryFile(dir=dp_dir, prefix=".dp-upload-", suffix=".part", delete=False) as tf:
            tmp_path = tf.name
            while chunk := await file.read(1024 * 1024):
                total_read += len(chunk)
                if total_read > datapack_service.MAX_DATAPACK_UPLOAD_BYTES:
                    raise ValueError("i18n:api.datapacks.archive_too_large")
                tf.write(chunk)

        meta = datapack_service.validate_datapack_zip(Path(tmp_path))
        os.replace(tmp_path, dest_path)
        tmp_path = None
    except (ValueError, UnsafePathError) as exc:
        raise _http_err(status.HTTP_400_BAD_REQUEST, exc, "api.datapacks.invalid_zip") from None
    finally:
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass

    audit_service.record(
        db,
        AuditAction.DATAPACK_UPLOAD,
        actor=current_user,
        target=clean_fname,
        server_id=server_id,
        request=request,
        detail={"pack_format": meta.get("pack_format")},
    )
    await db.commit()
    return {
        "message": "i18n:api.datapacks.uploaded",
        "name": clean_fname,
        "pack_format": meta.get("pack_format"),
    }


@router.post("/{server_id}/datapacks/toggle")
async def toggle_server_datapack(
    *,
    server_id: str,
    payload: DatapackToggleRequest,
    request: Request,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.file.write"))],
):
    """
    EN: Enable or disable an installed datapack entry inside the server's world directory.
    JA: 導入済みデータパックの有効・無効状態（.disabled 拡張子）を切り替える。
    """
    server = await _get_server_or_404(db, server_id)
    try:
        res = datapack_service.toggle_datapack(server, payload.name, payload.enable)
    except FileNotFoundError as exc:
        raise _http_err(status.HTTP_404_NOT_FOUND, exc, "api.datapacks.not_found") from None
    except (ValueError, UnsafePathError) as exc:
        raise _http_err(status.HTTP_400_BAD_REQUEST, exc, "api.datapacks.invalid_name") from None

    audit_service.record(
        db,
        AuditAction.DATAPACK_ENABLE if payload.enable else AuditAction.DATAPACK_DISABLE,
        actor=current_user,
        target=res["name"],
        server_id=server_id,
        request=request,
    )
    await db.commit()
    return {
        "message": "i18n:api.datapacks.toggled",
        **res,
        "server_running": _is_server_running(server_id, server),
    }


@router.delete("/{server_id}/datapacks/{name}")
async def delete_server_datapack(
    *,
    server_id: str,
    name: str,
    request: Request,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.file.delete"))],
):
    """
    EN: Delete a datapack archive or directory from the active world's datapacks folder.
    JA: ワールドの datapacks フォルダから指定されたデータパックを削除する。
    """
    server = await _get_server_or_404(db, server_id)
    try:
        datapack_service.delete_datapack(server, name)
    except FileNotFoundError as exc:
        raise _http_err(status.HTTP_404_NOT_FOUND, exc, "api.datapacks.not_found") from None
    except (ValueError, UnsafePathError) as exc:
        raise _http_err(status.HTTP_400_BAD_REQUEST, exc, "api.datapacks.invalid_name") from None

    audit_service.record(
        db,
        AuditAction.DATAPACK_DELETE,
        actor=current_user,
        target=name,
        server_id=server_id,
        request=request,
    )
    await db.commit()
    return {
        "message": "i18n:api.datapacks.deleted",
        "server_running": _is_server_running(server_id, server),
    }


@router.get("/{server_id}/datapacks/search")
async def search_modrinth_datapacks(
    *,
    server_id: str,
    query: Annotated[str, Query()] = "",
    version: Annotated[Optional[str], Query()] = None,
    sort: Annotated[str, Query()] = "relevance",
    limit: Annotated[int, Query()] = 30,
    offset: Annotated[int, Query()] = 0,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.file.read"))],
):
    """
    EN: Search Modrinth Data Pack catalog filtered by optional Minecraft version.
    JA: 任意の Minecraft バージョンで絞り込んで Modrinth Data Pack カタログを検索する。
    """
    server = await _get_server_or_404(db, server_id)
    facets = ['["project_type:datapack"]']
    if version:
        facets.append(f'["versions:{version}"]')

    chosen_index = sort if sort in ("relevance", "downloads", "newest", "updated") else "relevance"
    query_str = (query or "").strip()
    if not query_str and chosen_index == "relevance":
        chosen_index = "downloads"

    params: dict[str, str | int] = {
        "facets": f"[{','.join(facets)}]",
        "limit": min(max(limit, 1), 50),
        "offset": max(offset, 0),
        "index": chosen_index,
    }
    if query_str:
        params["query"] = query_str

    try:
        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.get(f"{MODRINTH_API}/search", params=params)
            resp.raise_for_status()
            data = resp.json()
    except httpx.HTTPError as exc:
        logger.warning("Modrinth datapack search failed: %s", exc)
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, detail="i18n:api.mods.upstream_error") from None

    hits = [
        {
            "id": h.get("project_id"),
            "slug": h.get("slug"),
            "title": h.get("title"),
            "description": h.get("description"),
            "author": h.get("author"),
            "downloads": h.get("downloads"),
            "icon_url": h.get("icon_url"),
            "supported_versions": h.get("versions", []),
        }
        for h in (data.get("hits") or [])
    ]
    return {
        "hits": hits,
        "total": int(data.get("total_hits") or 0),
        "mc_version": server.mc_version or "",
    }


@router.get("/{server_id}/datapacks/search/{project_id}")
async def get_modrinth_datapack_details(
    *,
    server_id: str,
    project_id: str,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.file.read"))],
):
    """
    EN: Retrieve Modrinth Data Pack details and compatible .zip release versions.
    JA: Modrinth Data Pack の詳細メタデータおよび対応済み .zip バージョン一覧を取得する。
    """
    server = await _get_server_or_404(db, server_id)
    cleaned_id = str(project_id or "").strip()
    if not _MODRINTH_ID_RE.match(cleaned_id):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="i18n:api.mods.invalid_identifier")

    mc_version = (server.mc_version or "").strip()
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            p_resp = await client.get(f"{MODRINTH_API}/project/{cleaned_id}")
            p_resp.raise_for_status()
            proj = p_resp.json()

            v_params = {"loaders": '["datapack"]'}
            if mc_version:
                v_params["game_versions"] = f'["{mc_version}"]'
            v_resp = await client.get(f"{MODRINTH_API}/project/{cleaned_id}/version", params=v_params)
            v_resp.raise_for_status()
            versions = v_resp.json()
    except httpx.HTTPError as exc:
        logger.warning("Modrinth datapack details failed for %s: %s", cleaned_id, exc)
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, detail="i18n:api.mods.upstream_error") from None

    return {
        "id": proj.get("id"),
        "title": proj.get("title"),
        "description": proj.get("description"),
        "author": proj.get("author"),
        "downloads": proj.get("downloads"),
        "icon_url": proj.get("icon_url"),
        "website_url": f"https://modrinth.com/datapack/{proj.get('slug', cleaned_id)}",
        "versions": [
            {
                "id": v.get("id"),
                "name": v.get("name"),
                "version_number": v.get("version_number"),
                "game_versions": v.get("game_versions", []),
                "date_published": v.get("date_published"),
                "files": [f for f in (v.get("files") or []) if str(f.get("filename") or "").lower().endswith(".zip")],
            }
            for v in (versions if isinstance(versions, list) else [])
        ],
    }


@router.post("/{server_id}/datapacks/install")
async def install_modrinth_datapack(
    *,
    server_id: str,
    payload: DatapackInstallRequest,
    request: Request,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.file.write"))],
):
    """
    EN: Download a verified Modrinth Data Pack .zip over HTTPS, validate archive safety, and place it into datapacks.
    JA: Modrinth CDN の HTTPS URL から .zip データパックを安全に取得・検証してワールドの datapacks へ配置する。
    """
    server = await _get_server_or_404(db, server_id)
    supported, _ = datapack_service.is_datapacks_supported(getattr(server, "server_type", ""))
    if not supported:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="i18n:api.datapacks.unsupported_server_type")

    try:
        safe_url = await validate_mod_download_url(payload.file_url, resolve_dns=True)
        clean_fname = _normalize_zip_filename(payload.filename)
        _, dp_dir = datapack_service.resolve_datapacks_dir(server)
        dp_dir.mkdir(parents=True, exist_ok=True)
        server_dir = Path(server.directory).resolve()
        ensure_no_symlink_ancestors(server_dir, dp_dir)
        dest_path = resolve_within(dp_dir, clean_fname)
        if dest_path.is_symlink():
            raise UnsafePathError("symlink destination rejected")
    except (ValueError, UnsafePathError) as exc:
        raise _http_err(status.HTTP_400_BAD_REQUEST, exc, "api.mods.invalid_download_url") from None

    part_path = dest_path.with_name(f".{dest_path.name}.part")
    try:
        await stream_mod_download(
            safe_url,
            part_path,
            max_bytes=datapack_service.MAX_DATAPACK_UPLOAD_BYTES,
            client_factory=httpx.AsyncClient,
        )
        meta = datapack_service.validate_datapack_zip(part_path)
        os.replace(part_path, dest_path)
    except (ValueError, UnsafePathError) as exc:
        if part_path.exists():
            part_path.unlink(missing_ok=True)
        raise _http_err(status.HTTP_400_BAD_REQUEST, exc, "api.datapacks.invalid_zip") from None
    except httpx.HTTPError as exc:
        if part_path.exists():
            part_path.unlink(missing_ok=True)
        logger.warning("Datapack download failed for %s: %s", safe_url, exc)
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, detail="i18n:api.mods.upstream_error") from None

    await _alertevt.emit_event(
        "config.datapack",
        server_id=server_id,
        label=clean_fname[:256],
        detail={"action": "install", "filename": clean_fname, "project_id": payload.project_id},
        created_by=current_user.username,
        source="user",
    )
    audit_service.record(
        db,
        AuditAction.DATAPACK_INSTALL,
        actor=current_user,
        target=clean_fname,
        server_id=server_id,
        request=request,
        detail={"pack_format": meta.get("pack_format"), "project_id": payload.project_id},
    )
    await db.commit()
    return {
        "message": f"i18n:api.datapacks.installed?name={_i18n_param(clean_fname)}",
        "name": clean_fname,
        "server_running": _is_server_running(server_id, server),
    }


@router.post("/{server_id}/datapacks/apply-live")
async def apply_live_datapack_command(
    *,
    server_id: str,
    payload: DatapackLiveApplyRequest,
    request: Request,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.console.write"))],
):
    """
    EN: Dispatch a validated 'datapack enable/disable' or 'reload' command to the running server console.
    JA: 稼働中のサーバーコンソールへ検証済みの 'datapack enable/disable' または 'reload' コマンドを送信する。
    """
    server = await _get_server_or_404(db, server_id)
    try:
        cmd = datapack_service.build_live_datapack_command(server, payload.action, payload.name)
    except FileNotFoundError as exc:
        raise _http_err(status.HTTP_404_NOT_FOUND, exc, "api.datapacks.not_found") from None
    except (ValueError, UnsafePathError) as exc:
        raise _http_err(status.HTTP_400_BAD_REQUEST, exc, "api.datapacks.invalid_action") from None

    proc = MinecraftManager.get(server_id)
    if proc is None or getattr(proc, "status", "") != "running":
        raise HTTPException(status.HTTP_409_CONFLICT, detail="i18n:api.datapacks.server_not_running")

    ok = await proc.send_command(cmd)
    if not ok:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, detail="i18n:api.datapacks.command_dispatch_failed")

    audit_service.record(
        db,
        AuditAction.DATAPACK_APPLY_LIVE,
        actor=current_user,
        target=cmd,
        server_id=server_id,
        request=request,
    )
    await db.commit()
    return {"message": "i18n:api.datapacks.live_applied", "command": cmd}
