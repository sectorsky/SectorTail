from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks, UploadFile, File
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import List
from database import get_db
from models import MinecraftServer, Backup, BackupProfile, AuditLog
from schemas import BackupCreate, BackupOut, BackupProfileCreate, BackupProfileOut
from core.security import get_current_user
from services import backup_service
from services.notification_service import NotificationService
from core.config import settings
import os
import shutil

router = APIRouter()

@router.get("/{server_id}/profiles", response_model=List[BackupProfileOut])
async def list_profiles(server_id: str, db: AsyncSession = Depends(get_db), current_user=Depends(get_current_user)):
    result = await db.execute(select(BackupProfile).where(BackupProfile.server_id == server_id))
    return result.scalars().all()

@router.post("/{server_id}/profiles", response_model=BackupProfileOut)
async def create_profile(server_id: str, payload: BackupProfileCreate, db: AsyncSession = Depends(get_db), current_user=Depends(get_current_user)):
    profile = BackupProfile(server_id=server_id, **payload.model_dump())
    db.add(profile)
    await db.commit()
    await db.refresh(profile)
    return profile

@router.patch("/{server_id}/profiles/{profile_id}", response_model=BackupProfileOut)
async def update_profile(server_id: str, profile_id: str, payload: BackupProfileCreate, db: AsyncSession = Depends(get_db), current_user=Depends(get_current_user)):
    result = await db.execute(select(BackupProfile).where(BackupProfile.id == profile_id, BackupProfile.server_id == server_id))
    profile = result.scalar_one_or_none()
    if not profile: raise HTTPException(404)
    for k, v in payload.model_dump().items():
        setattr(profile, k, v)
    await db.commit()
    await db.refresh(profile)
    return profile

@router.delete("/{server_id}/profiles/{profile_id}")
async def delete_profile(server_id: str, profile_id: str, db: AsyncSession = Depends(get_db), current_user=Depends(get_current_user)):
    result = await db.execute(select(BackupProfile).where(BackupProfile.id == profile_id, BackupProfile.server_id == server_id))
    profile = result.scalar_one_or_none()
    if not profile: raise HTTPException(404)
    await db.delete(profile)
    await db.commit()
    return {"message": "Deleted"}

@router.get("/{server_id}/list")
async def list_backups(server_id: str, db: AsyncSession = Depends(get_db), current_user=Depends(get_current_user)):
    items = await backup_service.list_backups(server_id)
    return {"backups": items}

@router.post("/{server_id}/profiles/{profile_id}/run")
async def run_profile_backup(
    server_id: str, profile_id: str, background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db), current_user=Depends(get_current_user)
):
    result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    server = result.scalar_one_or_none()
    if not server: raise HTTPException(404)

    p_result = await db.execute(select(BackupProfile).where(BackupProfile.id == profile_id))
    profile = p_result.scalar_one_or_none()
    if not profile: raise HTTPException(404)

    notif = await NotificationService.create(
        db, type="backup", title=f"Backup: {profile.name}", 
        message="Starting backup...", server_id=server_id, user_id=current_user.id
    )

    async def _run():
        from database import AsyncSessionLocal
        async with AsyncSessionLocal() as session:
            await backup_service.execute_profile_backup(session, profile, server, notif.id)

    background_tasks.add_task(_run)
    return {"message": "Backup started", "notification_id": notif.id}

@router.post("/{server_id}/preview")
async def preview_backup(server_id: str, body: dict, db: AsyncSession = Depends(get_db), current_user=Depends(get_current_user)):
    path = body.get("path", "")
    items = await backup_service.preview_backup(path)
    return {"items": items}

@router.post("/{server_id}/restore")
async def restore_backup(server_id: str, body: dict, background_tasks: BackgroundTasks, db: AsyncSession = Depends(get_db), current_user=Depends(get_current_user)):
    result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    server = result.scalar_one_or_none()
    if not server: raise HTTPException(404)

    backup_path = body.get("path", "")
    options = body.get("options", {})
    
    notif = await NotificationService.create(
        db, type="restore", title=f"Restore: {os.path.basename(backup_path)}", 
        message="Starting restore...", server_id=server_id, user_id=current_user.id
    )

    async def _run():
        from database import AsyncSessionLocal
        async with AsyncSessionLocal() as session:
            res = await backup_service.restore_backup(server_id, server.directory, backup_path, notif.id, options)
            if res.get("success"):
                await NotificationService.update(session, notif.id, progress=100, status="success", message="Restore completed")
            else:
                await NotificationService.update(session, notif.id, status="failed", message=res.get("error"))

    background_tasks.add_task(_run)
    return {"message": "Restore started", "notification_id": notif.id}

@router.delete("/{server_id}/delete")
async def delete_backup_endpoint(server_id: str, body: dict, db: AsyncSession = Depends(get_db), current_user=Depends(get_current_user)):
    ok = await backup_service.delete_backup(body.get("path", ""))
    return {"success": ok}

@router.post("/{server_id}/upload")
async def upload_backup(server_id: str, file: UploadFile = File(...), db: AsyncSession = Depends(get_db), current_user=Depends(get_current_user)):
    backup_dir = os.path.join(settings.BACKUP_DIR, server_id)
    os.makedirs(backup_dir, exist_ok=True)
    file_path = os.path.join(backup_dir, file.filename)
    
    with open(file_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
        
    return {"message": "Uploaded successfully", "path": file_path}
