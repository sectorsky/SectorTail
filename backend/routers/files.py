"""Files router - Web file manager"""
import os
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Query
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import Optional
from database import get_db
from models import MinecraftServer
from core.security import get_current_user
from services import file_service
from core.config import settings

router = APIRouter()


async def _get_server_dir(server_id: str, db: AsyncSession) -> str:
    if server_id == "global":
        return settings.SERVERS_DIR
    result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    server = result.scalar_one_or_none()
    if not server:
        raise HTTPException(404, detail="サーバーが見つかりません")
    return server.directory


@router.get("/{server_id}/list")
async def list_files(
    server_id: str,
    path: str = Query("", alias="path"),
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    base = await _get_server_dir(server_id, db)
    try:
        items = await file_service.list_directory(base, path)
        return {"items": items, "base": path}
    except ValueError as e:
        raise HTTPException(400, detail=str(e))


@router.get("/{server_id}/read")
async def read_file(
    server_id: str,
    path: str = Query(...),
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    base = await _get_server_dir(server_id, db)
    try:
        content = await file_service.read_file(base, path)
        return {"content": content}
    except Exception as e:
        raise HTTPException(400, detail=str(e))


@router.post("/{server_id}/write")
async def write_file(
    server_id: str,
    body: dict,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    base = await _get_server_dir(server_id, db)
    try:
        await file_service.write_file(base, body["path"], body["content"])
        return {"message": "保存しました"}
    except Exception as e:
        raise HTTPException(400, detail=str(e))


@router.delete("/{server_id}/delete")
async def delete_file(
    server_id: str,
    path: str = Query(...),
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    base = await _get_server_dir(server_id, db)
    ok = await file_service.delete_path(base, path)
    return {"success": ok}


@router.post("/{server_id}/move")
async def move_file(
    server_id: str,
    body: dict,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    base = await _get_server_dir(server_id, db)
    ok = await file_service.move_path(base, body["src"], body["dst"])
    return {"success": ok}


@router.post("/{server_id}/copy")
async def copy_file(
    server_id: str,
    body: dict,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    base = await _get_server_dir(server_id, db)
    ok = await file_service.copy_path(base, body["src"], body["dst"])
    return {"success": ok}


@router.post("/{server_id}/mkdir")
async def make_dir(
    server_id: str,
    body: dict,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    base = await _get_server_dir(server_id, db)
    ok = await file_service.create_directory(base, body["path"])
    return {"success": ok}


@router.post("/{server_id}/upload")
async def upload_file(
    server_id: str,
    file: UploadFile = File(...),
    path: str = Query(""),
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    base = await _get_server_dir(server_id, db)
    safe = file_service.safe_path(base, os.path.join(path, file.filename))
    os.makedirs(os.path.dirname(safe), exist_ok=True)
    content = await file.read()
    with open(safe, "wb") as f:
        f.write(content)
    return {"message": "アップロード完了", "path": os.path.relpath(safe, base)}


@router.get("/{server_id}/download")
async def download_file(
    server_id: str,
    path: str = Query(...),
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    base = await _get_server_dir(server_id, db)
    full_path = file_service.safe_path(base, path)
    if not os.path.isfile(full_path):
        raise HTTPException(404, detail="ファイルが見つかりません")
    return FileResponse(full_path, filename=os.path.basename(full_path))
