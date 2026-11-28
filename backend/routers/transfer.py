# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Server-to-server file transfer router.
JA: サーバー間ファイル転送ルーター。

Provides REST endpoints for querying eligible destination servers, detecting
filename conflicts before transferring, and dispatching asynchronous background
copy/move transfer jobs with audit trails and progress notifications.
"""

import logging
import os
from urllib.parse import quote

from core.dependencies import CurrentUser, DbSession
from database import AsyncSessionLocal
from fastapi import APIRouter, BackgroundTasks, HTTPException
from models import MinecraftServer, User
from schemas import (
    FileTransferRequest,
    TransferConflictCheckRequest,
)
from services import file_service, transfer_service
from services import permission_service as perms
from services.audit_service import AuditAction
from services.audit_service import record as audit_record
from services.notification_service import NotificationService
from services.path_safety import UnsafePathError, is_protected_launch_file
from services.server_order_service import server_order_clauses
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)
router = APIRouter()

# EN: Permissions required on destination server to allow file transfer operations.
# JA: ファイル転送操作を許可するために転送先サーバーに要求される権限一式。
DEST_REQUIRED_PERMISSIONS = (
    "server.file.write",  # EN: Create / edit / upload / move / copy / extract / JA: ファイル作成・編集・アップロード・移動・複製・展開
    "server.file.delete",  # EN: Delete conflicting files / JA: 競合ファイルの削除
    "server.file.read",  # EN: Browse and check existence / JA: ディレクトリ閲覧・実存確認
)


async def _assert_transfer_permission(
    db: AsyncSession,
    current_user,
    server_id: str,
    key: str,
) -> None:
    """
    EN: Validate specific file permission key and server scope on source or destination server.
    JA: 転送元または転送先サーバーに対して指定の権限キーとサーバースコープを検証する。
    """
    if getattr(current_user, "role", "user") == "admin":
        return
    # EN: Evaluate synthesized server permissions including denials, group rights, and scope.
    # JA: 個別拒否・許可、グループ権限、ロールとサーバースコープを合成してサーバー権限を評価する。
    if not await perms.user_has_server_permission(db, current_user, key, server_id):
        raise HTTPException(403, detail=f"i18n:api.servers.forbidden_scope?key={key}")


async def _get_server_or_404(
    db: AsyncSession,
    server_id: str,
    not_found_key: str,
) -> MinecraftServer:
    """
    EN: Fetch Minecraft server record or raise HTTP 404 with specified i18n key.
    JA: サーバー実体を取得し、存在しない場合は指定のi18nキーでHTTP 404を送出する。
    """
    result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    server = result.scalar_one_or_none()
    if not server:
        raise HTTPException(404, detail=not_found_key)
    return server


@router.get("/eligible-servers")
async def list_eligible_destination_servers(
    *,
    db: DbSession,
    current_user: CurrentUser,
):
    """
    EN: List servers eligible to act as file transfer destinations based on user permissions.
    JA: ユーザーが保有する権限に基づき、転送先として選択可能なサーバー一覧を返す。
    """
    result = await db.execute(select(MinecraftServer).order_by(*server_order_clauses()))
    all_servers = result.scalars().all()
    if getattr(current_user, "role", "user") == "admin":
        return [
            {
                "id": s.id,
                "name": s.name,
                "display_name": s.display_name or s.name,
                "server_type": s.server_type,
            }
            for s in all_servers
        ]

    eligible = []
    for s in all_servers:
        has_all = True
        for key in DEST_REQUIRED_PERMISSIONS:
            if not await perms.user_has_server_permission(db, current_user, key, s.id):
                has_all = False
                break
        if has_all:
            eligible.append(
                {
                    "id": s.id,
                    "name": s.name,
                    "display_name": s.display_name or s.name,
                    "server_type": s.server_type,
                }
            )
    return eligible


@router.post("/conflicts")
async def check_conflicts(
    *,
    payload: TransferConflictCheckRequest,
    db: DbSession,
    current_user: CurrentUser,
):
    """
    EN: Detect existing files or directories in the destination directory matching transfer items.
    JA: 転送先ディレクトリ内に転送対象と同名のファイル・ディレクトリが存在するかを検出する。
    """
    if payload.source_server_id:
        if payload.source_server_id == payload.destination_server_id:
            raise HTTPException(400, detail="i18n:api.transfer.same_server")
        await _assert_transfer_permission(db, current_user, payload.source_server_id, "server.file.read")
    for key in DEST_REQUIRED_PERMISSIONS:
        await _assert_transfer_permission(db, current_user, payload.destination_server_id, key)
    dst_server = await _get_server_or_404(db, payload.destination_server_id, "i18n:api.transfer.dst_not_found")
    try:
        conflicts = await transfer_service.detect_conflicts(
            dst_base=dst_server.directory,
            dst_dir=payload.destination_dir,
            names=payload.names,
        )
    except UnsafePathError:
        raise HTTPException(400, detail="i18n:api.transfer.invalid_path") from None
    return {"conflicts": conflicts}


# EN: Support routes with or without trailing slash to prevent HTTP 307 redirects.
# JA: HTTP 307リダイレクトを防止するため末尾スラッシュの有無に関わらずルーティングする。
@router.post("")
@router.post("/")
async def transfer_files(
    *,
    payload: FileTransferRequest,
    background_tasks: BackgroundTasks,
    db: DbSession,
    current_user: CurrentUser,
):
    """
    EN: Initiate asynchronous background file transfer job between servers.
    JA: サーバー間での非同期バックグラウンドファイル転送ジョブを開始する。
    """
    if not payload.paths:
        raise HTTPException(400, detail="i18n:api.transfer.no_paths")
    if payload.operation not in transfer_service.VALID_OPERATIONS:
        raise HTTPException(400, detail="i18n:api.transfer.invalid_operation")
    if payload.conflict_strategy not in transfer_service.VALID_CONFLICT_STRATEGIES:
        raise HTTPException(400, detail="i18n:api.transfer.invalid_strategy")
    if payload.source_server_id == payload.destination_server_id:
        raise HTTPException(400, detail="i18n:api.transfer.same_server")

    await _assert_transfer_permission(db, current_user, payload.source_server_id, "server.file.read")
    if payload.operation == "move":
        await _assert_transfer_permission(db, current_user, payload.source_server_id, "server.file.delete")
    for key in DEST_REQUIRED_PERMISSIONS:
        await _assert_transfer_permission(db, current_user, payload.destination_server_id, key)

    src_server = await _get_server_or_404(db, payload.source_server_id, "i18n:api.transfer.src_not_found")
    dst_server = await _get_server_or_404(db, payload.destination_server_id, "i18n:api.transfer.dst_not_found")

    is_admin = getattr(current_user, "role", "user") == "admin"
    for p in payload.paths:
        if not is_admin and is_protected_launch_file(p):
            raise HTTPException(403, detail="i18n:api.files.launch_script_admin_only")
        try:
            src_abs = file_service.safe_path(src_server.directory, p)
        except ValueError:
            raise HTTPException(400, detail="i18n:api.transfer.invalid_path") from None
        if not os.path.lexists(src_abs):
            raise HTTPException(404, detail="i18n:api.transfer.source_path_not_found")
    try:
        file_service.safe_path(dst_server.directory, payload.destination_dir)
    except ValueError:
        raise HTTPException(400, detail="i18n:api.transfer.invalid_path") from None

    notif = await NotificationService.create(
        db,
        type="transfer",
        title=(
            f"i18n:transfer.notif_title_{payload.operation}"
            f"?count={len(payload.paths)}"
            f"&server={quote(dst_server.display_name or dst_server.name)}"
        ),
        message="i18n:transfer.notif_starting",
        server_id=payload.source_server_id,
        user_id=current_user.id,
    )

    audit_record(
        db,
        AuditAction.TRANSFER_START,
        actor=current_user,
        target=f"{src_server.name} -> {dst_server.name}",
        detail={
            "operation": payload.operation,
            "conflict_strategy": payload.conflict_strategy,
            "source_server": src_server.name,
            "destination_server": dst_server.name,
            "source_paths": payload.paths,
            "destination_dir": payload.destination_dir,
            "notification_id": notif.id,
        },
    )
    await db.commit()

    actor_id = current_user.id
    notif_id = notif.id
    src_name = src_server.name
    dst_name = dst_server.name

    async def _run() -> None:
        """
        EN: Background transfer worker executing job in an isolated database session.
        JA: 独立したデータベースセッションで実行されるバックグラウンド転送ワーカー本体。
        """
        async with AsyncSessionLocal() as session:
            try:
                result = await transfer_service.execute_transfer_job(
                    session,
                    notification_id=notif_id,
                    src_base=src_server.directory,
                    dst_base=dst_server.directory,
                    paths=payload.paths,
                    dst_dir=payload.destination_dir,
                    operation=payload.operation,
                    conflict_strategy=payload.conflict_strategy,
                    reject_launch_files=not is_admin,
                )
                actor = await session.get(User, actor_id)
                if result.failed and result.succeeded:
                    action = AuditAction.TRANSFER_PARTIAL
                elif result.failed:
                    action = AuditAction.TRANSFER_FAILED
                else:
                    action = AuditAction.TRANSFER_COMPLETED
                audit_record(
                    session,
                    action,
                    actor=actor,
                    target=f"{src_name} -> {dst_name}",
                    detail={
                        "operation": payload.operation,
                        "conflict_strategy": payload.conflict_strategy,
                        "succeeded": [r.path for r in result.succeeded],
                        "failed": [{"path": r.path, "error": r.error} for r in result.failed],
                        "total_bytes": result.total_bytes,
                        "transferred_bytes": result.transferred_bytes,
                    },
                )
                await session.commit()
            except Exception as exc:  # noqa: BLE001
                logger.exception("transfer job failed: %s", exc)
                try:
                    await NotificationService.update(
                        session,
                        notif_id,
                        status="failed",
                        message=f"i18n:transfer.notif_failed?error={quote(str(exc)[:200])}",
                    )
                    actor = await session.get(User, actor_id)
                    audit_record(
                        session,
                        AuditAction.TRANSFER_FAILED,
                        actor=actor,
                        target=f"{src_name} -> {dst_name}",
                        detail={"error": str(exc)[:500]},
                    )
                    await session.commit()
                except Exception:  # noqa: BLE001
                    logger.exception("transfer failure handling failed")

    background_tasks.add_task(_run)
    return {
        "message": "i18n:api.transfer.started",
        "notification_id": notif_id,
    }
