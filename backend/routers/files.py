"""Files router - Web file manager"""
import os
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Query, BackgroundTasks
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import Optional
from database import get_db
from models import MinecraftServer
from core.security import get_current_user
from services import file_service
from services.notification_service import NotificationService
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


async def _emit_file_notification(
    db: AsyncSession,
    *,
    server_id: str,
    user_id: str | None,
    title: str,
    message: str,
    status: str = "success",
    progress: int = 100,
) -> None:
    notif = await NotificationService.create(
        db,
        type="file",
        title=title,
        message=message,
        server_id=None if server_id == "global" else server_id,
        user_id=user_id,
    )
    await NotificationService.update(
        db,
        notif.id,
        status=status,
        progress=progress,
        message=message,
    )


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
    # webkitdirectory でのアップロード時は file.filename に相対パスが含まれる
    safe = file_service.safe_path(base, os.path.join(path, file.filename))
    os.makedirs(os.path.dirname(safe), exist_ok=True)
    content = await file.read()
    with open(safe, "wb") as f:
        f.write(content)
    # 改修⑤: ハードコード英語/日本語を i18n キー形式へ変更。
    await _emit_file_notification(
        db,
        server_id=server_id,
        user_id=getattr(current_user, "id", None),
        title="i18n:files.notif_upload_title",
        message=f"i18n:files.notif_uploaded?path={os.path.relpath(safe, base)}",
    )
    return {"message": "i18n:files.uploaded", "path": os.path.relpath(safe, base)}


@router.get("/{server_id}/download")
async def download_file(
    server_id: str,
    path: str = Query(...),
    background_tasks: BackgroundTasks = BackgroundTasks(),
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    base = await _get_server_dir(server_id, db)
    full_path = file_service.safe_path(base, path)
    if not os.path.exists(full_path):
        raise HTTPException(404, detail="ファイルが見つかりません")
    
    if os.path.isdir(full_path):
        temp_zip = await file_service.create_batch_download_zip(base, [path])
        background_tasks.add_task(os.remove, temp_zip)
        await _emit_file_notification(
            db,
            server_id=server_id,
            user_id=getattr(current_user, "id", None),
            title="i18n:files.notif_download_title",
            message=f"i18n:files.notif_prepared_archive?path={path}",
        )
        return FileResponse(temp_zip, filename=f"{os.path.basename(full_path)}.zip")
        
    await _emit_file_notification(
        db,
        server_id=server_id,
        user_id=getattr(current_user, "id", None),
        title="i18n:files.notif_download_title",
        message=f"i18n:files.notif_prepared_file?path={path}",
    )
    return FileResponse(full_path, filename=os.path.basename(full_path))


@router.post("/{server_id}/rename")
async def rename_file(
    server_id: str,
    body: dict,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    base = await _get_server_dir(server_id, db)
    ok = await file_service.rename_path(base, body["old_path"], body["new_name"])
    if not ok: raise HTTPException(400, detail="リネームに失敗しました")
    return {"success": True}


@router.post("/{server_id}/compress")
async def compress_files(
    server_id: str,
    body: dict,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    base = await _get_server_dir(server_id, db)
    ok = await file_service.compress_paths(base, body["paths"], body["dest_name"])
    if not ok: raise HTTPException(400, detail="圧縮に失敗しました")
    await _emit_file_notification(
        db,
        server_id=server_id,
        user_id=getattr(current_user, "id", None),
        title="i18n:files.notif_archive_title",
        message=f"i18n:files.notif_archive_created?name={body['dest_name']}",
    )
    return {"success": True}


@router.post("/{server_id}/extract")
async def extract_file(
    server_id: str,
    body: dict,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    base = await _get_server_dir(server_id, db)
    ok = await file_service.extract_archive(base, body["path"])
    if not ok: raise HTTPException(400, detail="解凍に失敗しました")
    await _emit_file_notification(
        db,
        server_id=server_id,
        user_id=getattr(current_user, "id", None),
        title="i18n:files.notif_extract_title",
        message=f"i18n:files.notif_extracted?path={body['path']}",
    )
    return {"success": True}


@router.post("/{server_id}/batch-delete")
async def batch_delete(
    server_id: str,
    body: dict,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    base = await _get_server_dir(server_id, db)
    for p in body.get("paths",[]):
        await file_service.delete_path(base, p)
    return {"success": True}


@router.post("/{server_id}/batch-move")
async def batch_move(
    server_id: str,
    body: dict,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    base = await _get_server_dir(server_id, db)
    dst_dir = body.get("dst_dir", "")
    for p in body.get("paths",[]):
        dst = os.path.join(dst_dir, os.path.basename(p))
        await file_service.move_path(base, p, dst)
    return {"success": True}


@router.post("/{server_id}/batch-copy")
async def batch_copy(
    server_id: str,
    body: dict,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    base = await _get_server_dir(server_id, db)
    dst_dir = body.get("dst_dir", "")
    for p in body.get("paths",[]):
        dst = os.path.join(dst_dir, os.path.basename(p))
        await file_service.copy_path(base, p, dst)
    return {"success": True}


@router.post("/{server_id}/batch-download")
async def batch_download(
    server_id: str,
    body: dict,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    base = await _get_server_dir(server_id, db)
    paths = body.get("paths",[])
    if not paths: raise HTTPException(400, detail="パスが指定されていません")
    
    if len(paths) == 1 and os.path.isfile(file_service.safe_path(base, paths[0])):
        full_path = file_service.safe_path(base, paths[0])
        await _emit_file_notification(
            db,
            server_id=server_id,
            user_id=getattr(current_user, "id", None),
            title="i18n:files.notif_batch_download_title",
            message=f"i18n:files.notif_prepared_file?path={paths[0]}",
        )
        return FileResponse(full_path, filename=os.path.basename(full_path))
        
    temp_zip = await file_service.create_batch_download_zip(base, paths)
    background_tasks.add_task(os.remove, temp_zip)
    await _emit_file_notification(
        db,
        server_id=server_id,
        user_id=getattr(current_user, "id", None),
        title="i18n:files.notif_batch_download_title",
        message=f"i18n:files.notif_prepared_items?count={len(paths)}",
    )
    return FileResponse(temp_zip, filename="selected_files.zip")
