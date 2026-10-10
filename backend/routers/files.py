"""Files router - Web file manager"""

import os
from fastapi import APIRouter, Depends, HTTPException, Request, UploadFile, File, Query, BackgroundTasks
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import Optional
from database import get_db
from models import MinecraftServer
from core.security import (
    authenticate_token,
    get_current_user,
    oauth2_scheme_optional,
    require_permission,
    require_server_permission,
)
from core.rate_limiter import limiter  # [F-021] チケット発行のレート制限
from services import download_ticket_service  # [F-002] 短命ダウンロードチケット
from services import file_service
from services import permission_service as perms
from services.notification_service import NotificationService
from core.config import settings

router = APIRouter()


async def _check_file_perm(db, current_user, server_id: str, key: str) -> None:
    """server_id == "global" なら menu.files.read、それ以外は key + スコープを検査。"""
    from fastapi import HTTPException

    if getattr(current_user, "role", "user") == "admin":
        return
    if server_id == "global":
        if not await perms.user_has_permission(db, current_user, "menu.files.read"):
            raise HTTPException(403, detail="i18n:auth.permission_required?key=menu.files.read")
        return
    # [改修] サーバー依存権限は user_has_server_permission 単独で評価する
    # (個別 deny / allow / グループ権限 / ロール × スコープを正しい優先順位で 1 箇所合成)。
    if not await perms.user_has_server_permission(db, current_user, key, server_id):
        raise HTTPException(403, detail=f"i18n:api.servers.forbidden_scope?key={key}")


async def _get_server_dir(server_id: str, db: AsyncSession) -> str:
    if server_id == "global":
        return settings.SERVERS_DIR
    result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    server = result.scalar_one_or_none()
    if not server:
        raise HTTPException(404, detail="i18n:files.server_not_found")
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
    await _check_file_perm(db, current_user, server_id, "server.file.read")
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
    # [AUDIT-08] 読み込み文字コードを指定可能に (既定 utf-8 で後方互換)
    encoding: str = Query("utf-8"),
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    await _check_file_perm(db, current_user, server_id, "server.file.read")
    base = await _get_server_dir(server_id, db)
    try:
        content = await file_service.read_file(base, path, encoding=encoding)
        return {"content": content}
    except ValueError:
        # 非対応エンコーディング指定は i18n キーで返す
        raise HTTPException(400, detail=f"i18n:api.files.unsupported_encoding?encoding={encoding}")
    except Exception as e:
        raise HTTPException(400, detail=str(e))


@router.post("/{server_id}/write")
async def write_file(
    server_id: str,
    body: dict,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    await _check_file_perm(db, current_user, server_id, "server.file.write")
    base = await _get_server_dir(server_id, db)
    # [AUDIT-08] エディタのエンコーディング変換モーダルから渡される
    # encoding (shift_jis / cp932 / euc_jp / latin-1 等) を受け付ける。
    # 未指定時は従来どおり utf-8 (完全な後方互換)。
    encoding = str(body.get("encoding") or "utf-8")
    try:
        await file_service.write_file(base, body["path"], body["content"], encoding=encoding)
        # [i18n] ハードコードされていた日本語メッセージを i18n キー形式に変更
        return {"message": "i18n:api.files.saved"}
    except ValueError:
        raise HTTPException(400, detail=f"i18n:api.files.unsupported_encoding?encoding={encoding}")
    except Exception as e:
        raise HTTPException(400, detail=str(e))


@router.delete("/{server_id}/delete")
async def delete_file(
    server_id: str,
    path: str = Query(...),
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    await _check_file_perm(db, current_user, server_id, "server.file.delete")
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
    await _check_file_perm(db, current_user, server_id, "server.file.write")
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
    await _check_file_perm(db, current_user, server_id, "server.file.write")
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
    await _check_file_perm(db, current_user, server_id, "server.file.write")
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
    await _check_file_perm(db, current_user, server_id, "server.file.write")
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


@router.post("/{server_id}/download-ticket")
@limiter.limit("10/minute")  # [F-002/F-021] チケット発行のレート制限 (10 req/min)
async def create_download_ticket(
    request: Request,
    server_id: str,
    body: dict,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """[F-002] 認可済みユーザーに短命・ワンタイムのダウンロードチケットを発行する。

    URL クエリに生のアクセストークン (JWT) を載せる旧方式を廃止し、
    (user_id, server_id, path) に紐づく 60 秒有効・1 回消費の opaque な
    チケットで直接ダウンロードを認可する。
    """
    await _check_file_perm(db, current_user, server_id, "server.file.read")
    base = await _get_server_dir(server_id, db)
    path = str(body.get("path") or "")
    try:
        full_path = file_service.safe_path(base, path)
    except ValueError:
        raise HTTPException(400, detail="i18n:api.files.invalid_path")
    if not os.path.exists(full_path):
        raise HTTPException(404, detail="i18n:files.file_not_found")
    ticket = await download_ticket_service.create_ticket(
        user_id=str(getattr(current_user, "id", "")),
        server_id=server_id,
        path=path,
    )
    return {"ticket": ticket["token"], "expires_at": ticket["expires_at"]}


@router.get("/{server_id}/download")
async def download_file(
    server_id: str,
    path: str = Query(""),
    ticket: Optional[str] = Query(None),
    background_tasks: BackgroundTasks = BackgroundTasks(),
    db: AsyncSession = Depends(get_db),
    token: Optional[str] = Depends(oauth2_scheme_optional),
):
    # [F-002] チケット認証を優先する二重認証方式。
    #   (a) ?ticket= あり: ワンタイムチケットを消費し、発行時に束縛した
    #       (server_id, path) を復元する (Authorization ヘッダ不要。
    #       ブラウザ直接遷移からのダウンロードを可能にする)。
    #   (b) チケットなし: 従来通り Bearer トークン + server.file.read 権限を検査。
    if ticket:
        record = await download_ticket_service.consume_ticket(ticket)
        if not record or record["server_id"] != server_id:
            raise HTTPException(401, detail="i18n:api.files.download_ticket_invalid")
        path = record["path"]
        user_id = record["user_id"]
    else:
        if not token:
            raise HTTPException(401, detail="i18n:auth.invalid_credentials")
        current_user = await authenticate_token(db, token)
        await _check_file_perm(db, current_user, server_id, "server.file.read")
        user_id = getattr(current_user, "id", None)
    base = await _get_server_dir(server_id, db)
    try:
        full_path = file_service.safe_path(base, path)
    except ValueError:
        raise HTTPException(400, detail="i18n:api.files.invalid_path")
    if not os.path.exists(full_path):
        raise HTTPException(404, detail="i18n:files.file_not_found")

    if os.path.isdir(full_path):
        temp_zip = await file_service.create_batch_download_zip(base, [path])
        background_tasks.add_task(os.remove, temp_zip)
        await _emit_file_notification(
            db,
            server_id=server_id,
            user_id=user_id,
            title="i18n:files.notif_download_title",
            message=f"i18n:files.notif_prepared_archive?path={path}",
        )
        return FileResponse(temp_zip, filename=f"{os.path.basename(full_path)}.zip")

    await _emit_file_notification(
        db,
        server_id=server_id,
        user_id=user_id,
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
    await _check_file_perm(db, current_user, server_id, "server.file.write")
    base = await _get_server_dir(server_id, db)
    ok = await file_service.rename_path(base, body["old_path"], body["new_name"])
    if not ok:
        raise HTTPException(400, detail="i18n:files.rename_failed")
    return {"success": True}


@router.post("/{server_id}/compress")
async def compress_files(
    server_id: str,
    body: dict,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    await _check_file_perm(db, current_user, server_id, "server.file.write")
    base = await _get_server_dir(server_id, db)
    ok = await file_service.compress_paths(base, body["paths"], body["dest_name"])
    if not ok:
        raise HTTPException(400, detail="i18n:files.compress_failed")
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
    await _check_file_perm(db, current_user, server_id, "server.file.write")
    base = await _get_server_dir(server_id, db)
    ok = await file_service.extract_archive(base, body["path"])
    if not ok:
        raise HTTPException(400, detail="i18n:files.extract_error")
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
    await _check_file_perm(db, current_user, server_id, "server.file.delete")
    base = await _get_server_dir(server_id, db)
    for p in body.get("paths", []):
        await file_service.delete_path(base, p)
    return {"success": True}


@router.post("/{server_id}/batch-move")
async def batch_move(
    server_id: str,
    body: dict,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    await _check_file_perm(db, current_user, server_id, "server.file.write")
    base = await _get_server_dir(server_id, db)
    dst_dir = body.get("dst_dir", "")
    for p in body.get("paths", []):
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
    await _check_file_perm(db, current_user, server_id, "server.file.write")
    base = await _get_server_dir(server_id, db)
    dst_dir = body.get("dst_dir", "")
    for p in body.get("paths", []):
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
    await _check_file_perm(db, current_user, server_id, "server.file.read")
    base = await _get_server_dir(server_id, db)
    paths = body.get("paths", [])
    if not paths:
        raise HTTPException(400, detail="i18n:files.path_required")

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
