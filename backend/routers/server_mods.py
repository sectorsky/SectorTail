import logging
import os
import shutil
from typing import Annotated

from core.dependencies import DbSession
from core.security import require_server_permission
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from models import MinecraftServer, User
from services import alert_events as _alertevt
from services.mod_parser import parse_mod_jar
from services.path_safety import safe_join
from sqlalchemy import select

router = APIRouter()
logger = logging.getLogger(__name__)


def _get_mods_dirs(server: MinecraftServer) -> list[str]:
    """サーバータイプに応じてスキャン対象ディレクトリのリストを返す"""
    st = (server.server_type or "").lower()
    if st == "youer":
        # youer はハイブリッドのため mods と plugins の両方を対象とする
        return [
            os.path.join(server.directory, "mods"),
            os.path.join(server.directory, "plugins"),
        ]
    elif "fabric" in st or "forge" in st or "neoforge" in st:
        return [os.path.join(server.directory, "mods")]
    else:
        # vanilla, bedrock, paper 等は一律 plugins または対象外
        return [os.path.join(server.directory, "plugins")]


def _get_mods_dir(server: MinecraftServer) -> str:
    """サーバータイプに応じた既定の配置先フォルダ (upload 等) のパスを返す"""
    return _get_mods_dirs(server)[0]


def _find_mod_file(server: MinecraftServer, filename: str) -> tuple[str, str] | tuple[None, None]:
    """指定されたファイルが存在するディレクトリと完全パスを探す"""
    for d in _get_mods_dirs(server):
        try:
            p = safe_join(d, filename)
            if os.path.exists(p):
                return d, p
        except Exception:  # noqa: BLE001
            continue
    return None, None


@router.get("/{server_id}/mods")
async def list_server_mods(
    *, server_id: str,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.file.read"))],
):
    """サーバーにインストール済みのMod/Plugin一覧を取得"""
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
                # .jar, .disabled, .old を対象とする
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

    # ファイル名でソート
    mods.sort(key=lambda x: x["filename"].lower())
    return {"mods": mods}


@router.post("/{server_id}/mods/enable")
async def enable_server_mod(
    *, server_id: str,
    body: dict,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.file.write"))],
):
    """Mod/Pluginを有効化 (xxx.jar.disabled -> xxx.jar)"""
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

    # 監査イベント
    await _alertevt.emit_event(
        "config.mod",
        server_id=server_id,
        label=str(new_filename)[:256],
        detail={"action": "enable", "filename": new_filename},
        created_by=current_user.username,
        source="user",
    )

    return {"message": "i18n:api.mods.enabled"}


@router.post("/{server_id}/mods/disable")
async def disable_server_mod(
    *, server_id: str,
    body: dict,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.file.write"))],
):
    """Mod/Pluginを無効化 (xxx.jar -> xxx.jar.disabled)"""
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

    # 監査イベント
    await _alertevt.emit_event(
        "config.mod",
        server_id=server_id,
        label=str(filename)[:256],
        detail={"action": "disable", "filename": filename},
        created_by=current_user.username,
        source="user",
    )

    return {"message": "i18n:api.mods.disabled"}


@router.delete("/{server_id}/mods")
async def delete_server_mod(
    *, server_id: str,
    filename: str,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.file.delete"))],
):
    """Mod/Pluginを削除"""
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

    # 監査イベント
    await _alertevt.emit_event(
        "config.mod",
        server_id=server_id,
        label=str(filename)[:256],
        detail={"action": "delete", "filename": filename},
        created_by=current_user.username,
        source="user",
    )

    return {"message": "i18n:api.mods.deleted"}


@router.post("/{server_id}/mods/upload")
async def upload_server_mod(
    *, server_id: str,
    file: Annotated[UploadFile, File()] = ...,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.file.write"))],
):
    """Mod/Pluginを手動アップロード"""
    if not file.filename or not file.filename.endswith(".jar"):
        raise HTTPException(400, detail="i18n:api.mods.invalid_filename")

    result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    server = result.scalar_one_or_none()
    if not server:
        raise HTTPException(404, detail="i18n:api.files.server_not_found")

    target_dir = _get_mods_dir(server)
    os.makedirs(target_dir, exist_ok=True)

    target_path = safe_join(target_dir, file.filename)

    with open(target_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    # 監査イベント
    await _alertevt.emit_event(
        "config.mod",
        server_id=server_id,
        label=str(file.filename)[:256],
        detail={"action": "upload", "filename": file.filename},
        created_by=current_user.username,
        source="user",
    )

    return {"message": "i18n:api.mods.uploaded"}
