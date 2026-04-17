import os
import shutil

from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from core.config import settings
from core.security import get_current_user
from database import get_db
from models import BackupProfile, MinecraftServer
from schemas import BackupProfileCreate, BackupProfileOut
from services import backup_service
from services.notification_service import NotificationService

router = APIRouter()


@router.get("/{server_id}/profiles", response_model=list[BackupProfileOut])
async def list_profiles(server_id: str, db: AsyncSession = Depends(get_db), current_user=Depends(get_current_user)):
    result = await db.execute(select(BackupProfile).where(BackupProfile.server_id == server_id).order_by(BackupProfile.created_at.desc()))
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
    if not profile:
        raise HTTPException(404, detail="Backup profile not found")
    for key, value in payload.model_dump().items():
        setattr(profile, key, value)
    await db.commit()
    await db.refresh(profile)
    return profile


@router.delete("/{server_id}/profiles/{profile_id}")
async def delete_profile(server_id: str, profile_id: str, db: AsyncSession = Depends(get_db), current_user=Depends(get_current_user)):
    result = await db.execute(select(BackupProfile).where(BackupProfile.id == profile_id, BackupProfile.server_id == server_id))
    profile = result.scalar_one_or_none()
    if not profile:
        raise HTTPException(404, detail="Backup profile not found")
    await db.delete(profile)
    await db.commit()
    return {"message": "Deleted"}


@router.get("/{server_id}/list")
async def list_backups(server_id: str, db: AsyncSession = Depends(get_db), current_user=Depends(get_current_user)):
    items = await backup_service.list_backups(db, server_id)
    return {"backups": items}


@router.post("/{server_id}/profiles/{profile_id}/run")
async def run_profile_backup(server_id: str, profile_id: str, background_tasks: BackgroundTasks, db: AsyncSession = Depends(get_db), current_user=Depends(get_current_user)):
    server_result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    if server_result.scalar_one_or_none() is None:
        raise HTTPException(404, detail="Server not found")
    profile_result = await db.execute(select(BackupProfile).where(BackupProfile.id == profile_id, BackupProfile.server_id == server_id))
    profile = profile_result.scalar_one_or_none()
    if not profile:
        raise HTTPException(404, detail="Backup profile not found")
    notif = await NotificationService.create(
        db,
        type="backup",
        title=f"Backup: {profile.name}",
        message="Starting backup...",
        server_id=server_id,
        user_id=current_user.id,
    )

    async def _run() -> None:
        from database import AsyncSessionLocal
        from models import BackupProfile as ProfileModel, MinecraftServer as ServerModel

        async with AsyncSessionLocal() as session:
            profile_row = await session.execute(select(ProfileModel).where(ProfileModel.id == profile_id))
            server_row = await session.execute(select(ServerModel).where(ServerModel.id == server_id))
            fresh_profile = profile_row.scalar_one_or_none()
            fresh_server = server_row.scalar_one_or_none()
            if fresh_profile and fresh_server:
                await backup_service.execute_profile_backup(session, fresh_profile, fresh_server, notif.id)
            else:
                await NotificationService.update(session, notif.id, status="failed", message="Profile or server not found")

    background_tasks.add_task(_run)
    return {"message": "Backup started", "notification_id": notif.id}


@router.post("/{server_id}/preview")
async def preview_backup(server_id: str, body: dict, db: AsyncSession = Depends(get_db), current_user=Depends(get_current_user)):
    return {"items": await backup_service.preview_backup(body.get("path", ""))}


@router.post("/{server_id}/restore")
async def restore_backup(server_id: str, body: dict, background_tasks: BackgroundTasks, db: AsyncSession = Depends(get_db), current_user=Depends(get_current_user)):
    result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    server = result.scalar_one_or_none()
    if not server:
        raise HTTPException(404, detail="Server not found")
    backup_path = body.get("path", "")
    options = body.get("options", {})
    notif = await NotificationService.create(
        db,
        type="restore",
        title=f"Restore: {os.path.basename(backup_path)}",
        message="Starting restore...",
        server_id=server_id,
        user_id=current_user.id,
    )

    async def _run() -> None:
        from database import AsyncSessionLocal

        async with AsyncSessionLocal() as session:
            result_data = await backup_service.restore_backup(server_id, server.directory, backup_path, notif.id, options)
            if result_data.get("success"):
                await NotificationService.update(session, notif.id, progress=100, status="success", message="Restore completed")
            else:
                await NotificationService.update(session, notif.id, status="failed", message=result_data.get("error"))

    background_tasks.add_task(_run)
    return {"message": "Restore started", "notification_id": notif.id}


@router.delete("/{server_id}/delete")
async def delete_backup_endpoint(server_id: str, body: dict, db: AsyncSession = Depends(get_db), current_user=Depends(get_current_user)):
    return {"success": await backup_service.delete_backup(db, body.get("path", ""))}


@router.post("/{server_id}/upload")
async def upload_backup(server_id: str, file: UploadFile = File(...), db: AsyncSession = Depends(get_db), current_user=Depends(get_current_user)):
    backup_dir = os.path.join(settings.BACKUP_DIR, server_id)
    os.makedirs(backup_dir, exist_ok=True)
    file_path = os.path.join(backup_dir, file.filename)
    with open(file_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
    return {"message": "Uploaded successfully", "path": file_path}
