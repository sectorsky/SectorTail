"""
EN: Web file manager router for Minecraft servers and global server root.
JA: Minecraftサーバーおよびグローバルサーバー配下のWebファイルマネージャールーター。

Provides directory listing, file viewing/editing with encoding conversion, uploading,
one-time download tickets with rate limiting, archiving/unarchiving, and batch operations.
"""

import os
from typing import Annotated, Optional

from core.config import settings
from core.dependencies import CurrentUser, DbSession, OptionalOauthToken
from core.rate_limiter import limiter
from core.security import authenticate_token
from fastapi import APIRouter, BackgroundTasks, File, HTTPException, Query, Request, UploadFile
from fastapi.responses import FileResponse
from models import MinecraftServer
from services import audit_service, download_ticket_service, file_service, sevenzip
from services import permission_service as perms
from services.audit_service import AuditAction
from services.notification_service import NotificationService
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter()


async def _check_file_perm(db, current_user, server_id: str, key: str) -> None:
    """
    EN: Validate file permissions for global root or server-specific scoped keys.
    JA: グローバル階層用の権限またはサーバー固有のスコープ付き権限を検証する。
    """
    if getattr(current_user, "role", "user") == "admin":
        return
    if server_id == "global":
        if key == "server.file.read":
            if not await perms.user_has_permission(db, current_user, "menu.files.read"):
                raise HTTPException(403, detail="i18n:auth.permission_required?key=menu.files.read")
            return
        # EN: Modifying or deleting files in global root requires administrator role.
        # JA: グローバルルート配下でのファイル変更・削除・作成操作は管理者ロールを必須とする。
        raise HTTPException(403, detail="i18n:api.files.global_write_forbidden")
    # EN: Evaluate synthesized server permissions including granular denials, group roles, and server scope.
    # JA: 個別拒否・許可、グループ権限、ロールとサーバースコープを合成してサーバー権限を評価する。
    if not await perms.user_has_server_permission(db, current_user, key, server_id):
        raise HTTPException(403, detail=f"i18n:api.servers.forbidden_scope?key={key}")


async def _get_server_dir(server_id: str, db: AsyncSession) -> str:
    """
    EN: Resolve directory path for a server ID or return global servers directory.
    JA: サーバーIDに対応するディレクトリパスを解決するか、グローバルサーバーディレクトリを返す。
    """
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
) -> None:
    """
    EN: Emit async UI notification for file operations without blocking API responses.
    JA: API応答をブロックせずにファイル操作に関する非同期UI通知を発行する。
    """
    try:
        await NotificationService.emit(
            db,
            category="file",
            title=title,
            message=message,
            status=status,
            server_id=server_id if server_id != "global" else None,
            user_id=user_id,
        )
    except Exception:  # noqa: BLE001
        pass


@router.get("/{server_id}/list")
async def list_files(
    *,
    server_id: str,
    path: Annotated[str, Query()] = "",
    db: DbSession,
    current_user: CurrentUser,
):
    """
    EN: List files and subdirectories within the specified server directory path.
    JA: 指定されたサーバーディレクトリパス配下のファイルおよびサブディレクトリ一覧を取得する。
    """
    await _check_file_perm(db, current_user, server_id, "server.file.read")
    base = await _get_server_dir(server_id, db)
    try:
        items = await file_service.list_directory(base, path)
        return {"items": items, "base": path}
    except ValueError as e:
        raise HTTPException(400, detail=str(e)) from None


@router.get("/{server_id}/read")
async def read_file(
    *,
    server_id: str,
    path: Annotated[str, Query()] = ...,
    encoding: Annotated[str, Query()] = "utf-8",
    db: DbSession,
    current_user: CurrentUser,
):
    """
    EN: Read file contents decoded with the requested character encoding (default: UTF-8).
    JA: 指定された文字コード（既定値: UTF-8）でデコードしてファイル内容を読み込む。
    """
    await _check_file_perm(db, current_user, server_id, "server.file.read")
    base = await _get_server_dir(server_id, db)
    try:
        content = await file_service.read_file(base, path, encoding=encoding)
        return {"content": content}
    except ValueError:
        # EN: Return localized error key if requested character encoding is unsupported.
        # JA: 指定された文字エンコーディングが非対応の場合は i18n エラーキーを返す。
        raise HTTPException(400, detail=f"i18n:api.files.unsupported_encoding?encoding={encoding}") from None
    except Exception as e:  # noqa: BLE001
        raise HTTPException(400, detail=str(e)) from None


@router.post("/{server_id}/write")
async def write_file(
    *,
    server_id: str,
    body: dict,
    db: DbSession,
    current_user: CurrentUser,
):
    """
    EN: Save file contents encoded with the specified character set.
    JA: 指定された文字エンコーディングでファイル内容を保存する。
    """
    await _check_file_perm(db, current_user, server_id, "server.file.write")
    base = await _get_server_dir(server_id, db)
    # EN: Accept encoding requested by file editor modal (default: UTF-8).
    # JA: ファイルエディタから渡された文字エンコーディングを受け付ける（未指定時は UTF-8）。
    encoding = str(body.get("encoding") or "utf-8")
    try:
        await file_service.write_file(base, body["path"], body["content"], encoding=encoding)
        audit_service.record(
            db,
            AuditAction.FILE_WRITE,
            actor=current_user,
            target=str(body.get("path", "")),
            detail={"encoding": encoding},
            server_id=None if server_id == "global" else server_id,
        )
        await db.commit()
        return {"message": "i18n:api.files.saved"}
    except ValueError:
        raise HTTPException(400, detail=f"i18n:api.files.unsupported_encoding?encoding={encoding}") from None
    except Exception as e:  # noqa: BLE001
        raise HTTPException(400, detail=str(e)) from None


@router.delete("/{server_id}/delete")
async def delete_file(
    *,
    server_id: str,
    path: Annotated[str, Query()] = ...,
    db: DbSession,
    current_user: CurrentUser,
):
    """
    EN: Delete a file or recursively remove a directory.
    JA: ファイルまたはディレクトリを再帰的に削除する。
    """
    await _check_file_perm(db, current_user, server_id, "server.file.delete")
    base = await _get_server_dir(server_id, db)
    ok = await file_service.delete_path(base, path)
    if not ok:
        raise HTTPException(400, detail="i18n:files.delete_failed")
    await _emit_file_notification(
        db,
        server_id=server_id,
        user_id=getattr(current_user, "id", None),
        title="i18n:files.notif_delete_title",
        message=f"i18n:files.notif_deleted?path={path}",
    )
    audit_service.record(
        db,
        AuditAction.FILE_DELETE,
        actor=current_user,
        target=str(path),
        server_id=None if server_id == "global" else server_id,
    )
    await db.commit()
    return {"success": True}


@router.post("/{server_id}/mkdir")
async def make_directory(
    *,
    server_id: str,
    body: dict,
    db: DbSession,
    current_user: CurrentUser,
):
    """
    EN: Create a new subdirectory under the specified base path.
    JA: 指定された基準パス配下に新しいサブディレクトリを作成する。
    """
    await _check_file_perm(db, current_user, server_id, "server.file.write")
    base = await _get_server_dir(server_id, db)
    ok = await file_service.create_directory(base, body["path"])
    if not ok:
        raise HTTPException(400, detail="i18n:files.mkdir_failed")
    await _emit_file_notification(
        db,
        server_id=server_id,
        user_id=getattr(current_user, "id", None),
        title="i18n:files.notif_mkdir_title",
        message=f"i18n:files.notif_created_dir?path={body['path']}",
    )
    return {"success": True}


@router.post("/{server_id}/upload")
async def upload_file(
    *,
    server_id: str,
    file: Annotated[UploadFile, File()] = ...,
    path: Annotated[str, Query()] = "",
    db: DbSession,
    current_user: CurrentUser,
):
    """
    EN: Upload a single file into the specified target directory.
    JA: 指定された保存先ディレクトリに単一ファイルをアップロードする。
    """
    await _check_file_perm(db, current_user, server_id, "server.file.write")
    base = await _get_server_dir(server_id, db)
    raw_name = (file.filename or "").replace("\\", "/").lstrip("/").strip()
    if not raw_name or "\x00" in raw_name:
        raise HTTPException(400, detail="i18n:api.files.invalid_path")
    rel_target = os.path.join(path, raw_name) if path else raw_name
    # EN: Webkit directory uploads preserve relative paths in filename.
    # JA: ディレクトリ構造アップロード時は filename に相対パスが含まれるため safe_path で結合する。
    safe = file_service.safe_path(base, rel_target)
    os.makedirs(os.path.dirname(safe), exist_ok=True)
    # EN: Stream file chunks directly to disk to prevent RAM exhaustion on large transfers.
    # JA: 大容量ファイル転送時のメモリ枯渇を防止するため、チャンク単位でディスクへストリーム書き込みを行う。
    with open(safe, "wb") as f:
        while chunk := await file.read(1024 * 1024):
            f.write(chunk)
    await _emit_file_notification(
        db,
        server_id=server_id,
        user_id=getattr(current_user, "id", None),
        title="i18n:files.notif_upload_title",
        message=f"i18n:files.notif_uploaded?path={os.path.relpath(safe, base)}",
    )
    return {"message": "i18n:files.uploaded", "path": os.path.relpath(safe, base)}


@router.post("/{server_id}/download-ticket")
@limiter.limit("10/minute")
async def create_download_ticket(
    *,
    request: Request,
    server_id: str,
    body: dict,
    db: DbSession,
    current_user: CurrentUser,
):
    """
    EN: Issue a short-lived single-use opaque ticket for authenticated file downloads.
    JA: 認可済みユーザーに対して短命・ワンタイムの不透明ダウンロードチケットを発行する。

    Avoids exposing long-lived JWTs in URL query parameters. The opaque ticket binds
    (user_id, server_id, path) with 60-second expiration and single-use redemption.
    """
    await _check_file_perm(db, current_user, server_id, "server.file.read")
    base = await _get_server_dir(server_id, db)
    path = str(body.get("path") or "")
    try:
        full_path = file_service.safe_path(base, path)
    except ValueError:
        raise HTTPException(400, detail="i18n:api.files.invalid_path") from None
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
    *,
    server_id: str,
    path: Annotated[str, Query()] = "",
    ticket: Annotated[Optional[str], Query()] = None,
    background_tasks: BackgroundTasks = BackgroundTasks(),  # noqa: B008
    db: DbSession,
    token: OptionalOauthToken,
):
    """
    EN: Download a file or compressed directory stream via one-time ticket or bearer token.
    JA: ワンタイムチケットまたはBearerトークンを用いてファイル/圧縮ディレクトリをダウンロードする。
    """
    # EN: Support dual auth: one-time ticket query parameter or Bearer authorization header.
    # JA: ワンタイムチケット（URLパラメータ）またはBearerヘッダーによる二重認証をサポートする。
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
        raise HTTPException(400, detail="i18n:api.files.invalid_path") from None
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
    *,
    server_id: str,
    body: dict,
    db: DbSession,
    current_user: CurrentUser,
):
    """
    EN: Rename a file or directory within the server workspace.
    JA: サーバーワークスペース内のファイルまたはディレクトリをリネームする。
    """
    await _check_file_perm(db, current_user, server_id, "server.file.write")
    base = await _get_server_dir(server_id, db)
    ok = await file_service.rename_path(base, body["old_path"], body["new_name"])
    if not ok:
        raise HTTPException(400, detail="i18n:files.rename_failed")
    audit_service.record(
        db,
        AuditAction.FILE_RENAME,
        actor=current_user,
        target=str(body["old_path"]),
        detail={"new_name": str(body["new_name"])},
        server_id=None if server_id == "global" else server_id,
    )
    await db.commit()
    return {"success": True}


@router.post("/{server_id}/compress")
async def compress_files(
    *,
    server_id: str,
    body: dict,
    db: DbSession,
    current_user: CurrentUser,
):
    """
    EN: Compress multiple files or directories into a zip archive.
    JA: 複数のファイルまたはディレクトリをZIPアーカイブに圧縮する。
    """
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
    audit_service.record(
        db,
        AuditAction.FILE_COMPRESS,
        actor=current_user,
        target=str(body["dest_name"]),
        detail={"count": len(body.get("paths") or [])},
        server_id=None if server_id == "global" else server_id,
    )
    await db.commit()
    return {"success": True}


@router.post("/{server_id}/extract")
async def extract_file(
    *,
    server_id: str,
    body: dict,
    db: DbSession,
    current_user: CurrentUser,
):
    """
    EN: Extract an archive file into its current parent directory.
    JA: アーカイブファイルをその親ディレクトリ配下に展開する。
    """
    await _check_file_perm(db, current_user, server_id, "server.file.write")
    base = await _get_server_dir(server_id, db)
    try:
        ok = await file_service.extract_archive(base, body["path"])
    except (sevenzip.RarExtractorUnavailable, sevenzip.SevenZipUnavailable) as exc:
        raise HTTPException(422, detail=str(exc) or "i18n:files.rar_extractor_unavailable") from exc
    if not ok:
        raise HTTPException(400, detail="i18n:files.extract_error")
    await _emit_file_notification(
        db,
        server_id=server_id,
        user_id=getattr(current_user, "id", None),
        title="i18n:files.notif_extract_title",
        message=f"i18n:files.notif_extracted?path={body['path']}",
    )
    audit_service.record(
        db,
        AuditAction.FILE_EXTRACT,
        actor=current_user,
        target=str(body["path"]),
        server_id=None if server_id == "global" else server_id,
    )
    await db.commit()
    return {"success": True}


@router.post("/{server_id}/batch-delete")
async def batch_delete(
    *,
    server_id: str,
    body: dict,
    db: DbSession,
    current_user: CurrentUser,
):
    """
    EN: Batch delete multiple file or directory paths.
    JA: 複数のファイルまたはディレクトリパスを一括削除する。
    """
    await _check_file_perm(db, current_user, server_id, "server.file.delete")
    base = await _get_server_dir(server_id, db)
    paths = body.get("paths", [])
    for p in paths:
        await file_service.delete_path(base, p)
    audit_service.record(
        db,
        AuditAction.FILE_BATCH_DELETE,
        actor=current_user,
        target=f"{len(paths)} items",
        detail={"paths": [str(p) for p in paths[:20]]},
        server_id=None if server_id == "global" else server_id,
    )
    await db.commit()
    return {"success": True}


@router.post("/{server_id}/batch-move")
async def batch_move(
    *,
    server_id: str,
    body: dict,
    db: DbSession,
    current_user: CurrentUser,
):
    """
    EN: Batch move multiple files or directories into a target directory.
    JA: 複数のファイルまたはディレクトリを指定の移動先ディレクトリに一括移動する。
    """
    await _check_file_perm(db, current_user, server_id, "server.file.write")
    base = await _get_server_dir(server_id, db)
    dst_dir = body.get("dst_dir", "")
    for p in body.get("paths", []):
        dst = os.path.join(dst_dir, os.path.basename(p))
        await file_service.move_path(base, p, dst)
    return {"success": True}


@router.post("/{server_id}/batch-copy")
async def batch_copy(
    *,
    server_id: str,
    body: dict,
    db: DbSession,
    current_user: CurrentUser,
):
    """
    EN: Batch duplicate multiple files or directories into a target directory.
    JA: 複数のファイルまたはディレクトリを指定の複製先ディレクトリに一括コピーする。
    """
    await _check_file_perm(db, current_user, server_id, "server.file.write")
    base = await _get_server_dir(server_id, db)
    dst_dir = body.get("dst_dir", "")
    for p in body.get("paths", []):
        dst = os.path.join(dst_dir, os.path.basename(p))
        await file_service.copy_path(base, p, dst)
    return {"success": True}


@router.post("/{server_id}/batch-download")
async def batch_download(
    *,
    server_id: str,
    body: dict,
    background_tasks: BackgroundTasks,
    db: DbSession,
    current_user: CurrentUser,
):
    """
    EN: Create and stream a ZIP archive containing multiple selected files or folders.
    JA: 選択された複数のファイル・フォルダを含むZIPアーカイブを生成してダウンロードストリームを返す。
    """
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
