from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import List
from database import get_db
from models import MinecraftServer, Backup, AuditLog
from schemas import BackupCreate, BackupOut
from core.security import get_current_user
from services import backup_service
import os

router = APIRouter()


@router.get("/{server_id}/list")
async def list_backups(server_id: str, db: AsyncSession = Depends(get_db), current_user=Depends(get_current_user)):
    items = await backup_service.list_backups(server_id)
    return {"backups": items}


@router.post("/{server_id}/create")
async def create_backup(
    server_id: str,
    payload: BackupCreate,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    server = result.scalar_one_or_none()
    if not server:
        raise HTTPException(404, detail="サーバーが見つかりません")

    backup_obj = Backup(
        server_id=server_id,
        name=payload.name or f"backup_{server.name}",
        path="",
        status="pending",
    )
    db.add(backup_obj)
    db.add(AuditLog(user_id=current_user.id, action="backup_create", target=server.name))
    await db.commit()

    from services.task_manager import TaskManager
    task = TaskManager.create(
        label=f"Backup {backup_obj.name}",
        task_type="backup",
        server_id=server_id,
        detail="Starting backup..."
    )

    async def run_backup():
        res = await backup_service.create_backup(server_id, server.directory, backup_obj.name, task.id)
        from database import AsyncSessionLocal
        from sqlalchemy import update
        async with AsyncSessionLocal() as sess:
            await sess.execute(
                update(Backup).where(Backup.id == backup_obj.id).values(
                    path=res.get("path", ""),
                    size_bytes=res.get("size_bytes", 0),
                    status="done" if res.get("success") else "failed",
                )
            )
            await sess.commit()
        await backup_service.cleanup_old_backups(server_id)

    background_tasks.add_task(run_backup)
    return {"message": "バックアップを開始しました", "id": backup_obj.id}


@router.post("/{server_id}/restore")
async def restore_backup(
    server_id: str,
    body: dict,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    server = result.scalar_one_or_none()
    if not server:
        raise HTTPException(404)

    backup_path = body.get("path", "")
    
    from services.task_manager import TaskManager
    import os
    task = TaskManager.create(
        label=f"Restore {os.path.basename(backup_path)}",
        task_type="restore",
        server_id=server_id,
        detail="Starting restore..."
    )

    res = await backup_service.restore_backup(server_id, server.directory, backup_path, task.id)
    db.add(AuditLog(user_id=current_user.id, action="backup_restore", target=server.name, detail=backup_path))
    await db.commit()
    return res


@router.delete("/{server_id}/delete")
async def delete_backup_endpoint(
    server_id: str,
    body: dict,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    ok = await backup_service.delete_backup(body.get("path", ""))
    return {"success": ok}
