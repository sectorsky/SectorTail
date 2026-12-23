# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Minecraft server mods and plugins file management router.
JA: MinecraftサーバーのMod・プラグインファイル管理ルーター。

Provides endpoints for listing, enabling, disabling, uploading, and deleting
JAR files located in the server's mods or plugins directory based on server type.
"""

import logging
import os
import shutil
import tempfile
from pathlib import Path
from typing import Annotated, Optional

from core.dependencies import DbSession
from core.security import require_server_permission
from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from models import MinecraftServer, User
from services import alert_events as _alertevt
from services import audit_service
from services.audit_service import AuditAction
from services.mod_destination import (
    find_existing_artifact,
    get_artifact_search_dirs,
    resolve_artifact_dir,
)
from services.mod_parser import parse_mod_jar
from services.path_safety import ensure_no_symlink_ancestors, safe_join
from sqlalchemy import select

router = APIRouter()
logger = logging.getLogger(__name__)
_MAX_MOD_UPLOAD_BYTES = 512 * 1024 * 1024


def _get_mods_dirs(server: MinecraftServer) -> list[str]:
    """
    EN: Return list of mod and plugin directories to scan based on server type.
    JA: サーバータイプに応じてスキャン対象ディレクトリのリストを返す。
    """
    return get_artifact_search_dirs(server)


def _get_mods_dir(server: MinecraftServer) -> str:
    """
    EN: Return primary destination directory for mod/plugin uploads.
    JA: サーバータイプに応じた既定の配置先フォルダ（アップロード先など）のパスを返す。
    """
    return resolve_artifact_dir(server)


def _find_mod_file(server: MinecraftServer, filename: str) -> tuple[str, str] | tuple[None, None]:
    """
    EN: Locate the directory and absolute path for a specified mod/plugin filename.
    JA: 指定されたファイルが存在するディレクトリと完全パスを探す。
    """
    return find_existing_artifact(server, filename)


@router.get("/{server_id}/mods")
async def list_server_mods(
    *,
    server_id: str,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.file.read"))],
):
    """
    EN: List installed mods and plugins for a server, including metadata and enable status.
    JA: サーバーにインストール済みのMod/プラグイン一覧（メタデータおよび有効状態含む）を取得する。
    """
    result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    server = result.scalar_one_or_none()
    if not server:
        raise HTTPException(404, detail="i18n:api.files.server_not_found")

    dirs = _get_mods_dirs(server)
    mods = []
    seen_names = set()

    for d in dirs:
        if not os.path.exists(d):
            continue
        for entry in os.scandir(d):
            if entry.is_file():
                name = entry.name
                if name in seen_names:
                    continue
                # EN: Target active .jar, disabled .disabled, and backup .old files.
                # JA: 有効な .jar、無効化された .disabled、バックアップ .old を対象とする。
                if not (name.endswith(".jar") or name.endswith(".disabled") or name.endswith(".old")):
                    continue

                status = "enabled"
                if name.endswith(".disabled"):
                    status = "disabled"
                elif name.endswith(".old"):
                    status = "old"

                stat = entry.stat()
                seen_names.add(name)
                meta = parse_mod_jar(entry.path)
                mods.append(
                    {
                        "filename": name,
                        "status": status,
                        "size": stat.st_size,
                        "modified_at": stat.st_mtime,
                        "relative_path": os.path.relpath(entry.path, server.directory).replace("\\", "/"),
                        "name": meta.get("name"),
                        "version": meta.get("version"),
                        "description": meta.get("description"),
                        "authors": meta.get("authors", []),
                        "icon": meta.get("icon"),
                    }
                )

    # EN: Sort alphabetically by filename for deterministic presentation.
    # JA: 決定論的な表示順序のためファイル名で昇順ソートする。
    mods.sort(key=lambda x: x["filename"].lower())
    return {"mods": mods}


@router.post("/{server_id}/mods/enable")
async def enable_server_mod(
    *,
    server_id: str,
    body: dict,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.file.write"))],
):
    """
    EN: Enable a disabled mod or plugin by renaming .jar.disabled back to .jar.
    JA: .jar.disabled を .jar にリネームしてMod/プラグインを有効化する。
    """
    filename = body.get("filename")
    if not filename or not filename.endswith(".disabled"):
        raise HTTPException(400, detail="i18n:api.mods.invalid_filename")

    result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    server = result.scalar_one_or_none()
    if not server:
        raise HTTPException(404, detail="i18n:api.files.server_not_found")

    target_dir, old_path = _find_mod_file(server, filename)
    if not target_dir or not old_path or not os.path.exists(old_path):
        raise HTTPException(404, detail="i18n:api.files.not_found")

    new_filename = filename[:-9]  # remove .disabled
    new_path = safe_join(target_dir, new_filename)

    if os.path.exists(new_path):
        raise HTTPException(400, detail="i18n:api.mods.conflict")

    os.rename(old_path, new_path)

    # EN: Emit audit event for enabling mod.
    # JA: Mod有効化の監査イベントを発行する。
    await _alertevt.emit_event(
        "config.mod",
        server_id=server_id,
        label=str(new_filename)[:256],
        detail={"action": "enable", "filename": new_filename},
        created_by=current_user.username,
        source="user",
    )
    audit_service.record(
        db,
        AuditAction.MOD_ENABLE,
        actor=current_user,
        target=str(new_filename),
        detail={"previous_filename": filename},
        server_id=server_id,
    )
    await db.commit()

    return {"message": "i18n:api.mods.enabled"}


@router.post("/{server_id}/mods/disable")
async def disable_server_mod(
    *,
    server_id: str,
    body: dict,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.file.write"))],
):
    """
    EN: Disable an active mod or plugin by appending .disabled to its filename.
    JA: ファイル名末尾に .disabled を付与してMod/プラグインを無効化する。
    """
    filename = body.get("filename")
    if not filename or not filename.endswith(".jar"):
        raise HTTPException(400, detail="i18n:api.mods.invalid_filename")

    result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    server = result.scalar_one_or_none()
    if not server:
        raise HTTPException(404, detail="i18n:api.files.server_not_found")

    target_dir, old_path = _find_mod_file(server, filename)
    if not target_dir or not old_path or not os.path.exists(old_path):
        raise HTTPException(404, detail="i18n:api.files.not_found")

    new_filename = filename + ".disabled"
    new_path = safe_join(target_dir, new_filename)

    if os.path.exists(new_path):
        raise HTTPException(400, detail="i18n:api.mods.conflict")

    os.rename(old_path, new_path)

    # EN: Emit audit event for disabling mod.
    # JA: Mod無効化の監査イベントを発行する。
    await _alertevt.emit_event(
        "config.mod",
        server_id=server_id,
        label=str(filename)[:256],
        detail={"action": "disable", "filename": filename},
        created_by=current_user.username,
        source="user",
    )
    audit_service.record(
        db,
        AuditAction.MOD_DISABLE,
        actor=current_user,
        target=str(filename),
        detail={"new_filename": new_filename},
        server_id=server_id,
    )
    await db.commit()

    return {"message": "i18n:api.mods.disabled"}


@router.delete("/{server_id}/mods")
async def delete_server_mod(
    *,
    server_id: str,
    filename: str,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.file.delete"))],
):
    """
    EN: Permanently remove a mod or plugin JAR file from the server.
    JA: サーバーからModまたはプラグインのJARファイルを完全に削除する。
    """
    if not filename:
        raise HTTPException(400, detail="i18n:api.mods.invalid_filename")

    result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    server = result.scalar_one_or_none()
    if not server:
        raise HTTPException(404, detail="i18n:api.files.server_not_found")

    target_dir, target_path = _find_mod_file(server, filename)
    if not target_dir or not target_path or not os.path.exists(target_path):
        raise HTTPException(404, detail="i18n:api.files.not_found")

    os.remove(target_path)

    try:
        from services.automation_engine.state_tracker import AutomationStateTracker

        AutomationStateTracker.instance().record_event(server_id, "update.removed")
    except Exception:  # noqa: BLE001
        pass

    # EN: Emit audit event for deleting mod.
    # JA: Mod削除の監査イベントを発行する。
    await _alertevt.emit_event(
        "config.mod",
        server_id=server_id,
        label=str(filename)[:256],
        detail={"action": "delete", "filename": filename},
        created_by=current_user.username,
        source="user",
    )
    audit_service.record(
        db,
        AuditAction.MOD_DELETE,
        actor=current_user,
        target=str(filename),
        server_id=server_id,
    )
    await db.commit()

    return {"message": "i18n:api.mods.deleted"}


@router.post("/{server_id}/mods/upload")
async def upload_server_mod(
    *,
    server_id: str,
    file: Annotated[UploadFile, File()] = ...,
    target_dir: Annotated[Optional[str], Query()] = None,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.file.write"))],
):
    """
    EN: Manually upload a mod or plugin JAR file to the server, auto-routing Youer artifacts via JAR metadata or target_dir.
    JA: サーバーにModまたはプラグインのJARファイルを手動アップロードする。Youer では JAR メタデータまたは target_dir により配置先を解決する。
    """
    raw_name = str(file.filename or "")
    clean_name = os.path.basename(raw_name.replace("\\", "/")).strip()
    if (
        not clean_name
        or clean_name in (".", "..")
        or "/" in raw_name
        or "\\" in raw_name
        or "\x00" in clean_name
        or not clean_name.endswith(".jar")
    ):
        raise HTTPException(400, detail="i18n:api.mods.invalid_filename")

    normalized_target = (target_dir or "").strip().lower() or None
    if normalized_target == "auto":
        normalized_target = None
    if normalized_target is not None and normalized_target not in ("mods", "plugins"):
        raise HTTPException(400, detail="i18n:api.mods.invalid_target_dir")

    result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    server = result.scalar_one_or_none()
    if not server:
        raise HTTPException(404, detail="i18n:api.files.server_not_found")

    with tempfile.TemporaryDirectory() as tmpdir:
        staged_path = os.path.join(tmpdir, "upload.jar")
        total_written = 0
        with open(staged_path, "wb") as buffer:
            while True:
                chunk = await file.read(65536)
                if not chunk:
                    break
                total_written += len(chunk)
                if total_written > _MAX_MOD_UPLOAD_BYTES:
                    raise HTTPException(413, detail="i18n:api.files.file_too_large")
                buffer.write(chunk)

        dest_dir = resolve_artifact_dir(
            server,
            jar_path_or_bytes=staged_path,
            explicit_target=normalized_target,
        )
        os.makedirs(dest_dir, exist_ok=True)
        target_path = safe_join(dest_dir, clean_name)
        ensure_no_symlink_ancestors(Path(server.directory).resolve(), Path(target_path).parent)
        if Path(target_path).is_symlink():
            raise HTTPException(400, detail="i18n:api.files.invalid_path")
        shutil.move(staged_path, target_path)

    try:
        from services.automation_engine.state_tracker import AutomationStateTracker

        AutomationStateTracker.instance().record_event(server_id, "update.added")
    except Exception:  # noqa: BLE001
        pass

    # EN: Emit audit event for uploaded mod.
    # JA: Modアップロードの監査イベントを発行する。
    await _alertevt.emit_event(
        "config.mod",
        server_id=server_id,
        label=str(file.filename)[:256],
        detail={"action": "upload", "filename": file.filename},
        created_by=current_user.username,
        source="user",
    )
    rel_path = os.path.relpath(target_path, server.directory).replace("\\", "/")
    audit_service.record(
        db,
        AuditAction.MOD_UPLOAD,
        actor=current_user,
        target=str(file.filename),
        detail={"relative_path": rel_path},
        server_id=server_id,
    )
    await db.commit()

    return {
        "message": "i18n:api.mods.uploaded",
        "relative_path": rel_path,
    }
