from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import List, Optional
import json
from database import get_db
from models import SchedulerProfile
from schemas import SchedulerProfileCreate, SchedulerProfileOut
from core.security import require_admin, get_current_user

router = APIRouter()

@router.get("/profiles", response_model=List[SchedulerProfileOut])
async def list_profiles(
    server_id: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    stmt = select(SchedulerProfile)
    if server_id:
        stmt = stmt.where(SchedulerProfile.server_id == server_id)
    else:
        stmt = stmt.where(SchedulerProfile.server_id == None)
    result = await db.execute(stmt.order_by(SchedulerProfile.created_at.desc()))
    return result.scalars().all()

@router.post("/profiles", response_model=SchedulerProfileOut)
async def create_profile(
    payload: SchedulerProfileCreate,
    request: Request,
    server_id: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    profile = SchedulerProfile(**payload.model_dump(), server_id=server_id)
    db.add(profile)
    await db.commit()
    await db.refresh(profile)
    await request.app.state.scheduler.reload_from_db()
    return profile

@router.patch("/profiles/{profile_id}", response_model=SchedulerProfileOut)
async def update_profile(
    profile_id: str,
    payload: SchedulerProfileCreate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    result = await db.execute(select(SchedulerProfile).where(SchedulerProfile.id == profile_id))
    profile = result.scalar_one_or_none()
    if not profile: raise HTTPException(404)
    for k, v in payload.model_dump().items():
        setattr(profile, k, v)
    await db.commit()
    await db.refresh(profile)
    await request.app.state.scheduler.reload_from_db()
    return profile

@router.delete("/profiles/{profile_id}")
async def delete_profile(
    profile_id: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    result = await db.execute(select(SchedulerProfile).where(SchedulerProfile.id == profile_id))
    profile = result.scalar_one_or_none()
    if not profile: raise HTTPException(404)
    await db.delete(profile)
    await db.commit()
    await request.app.state.scheduler.reload_from_db()
    return {"message": "Deleted"}

@router.patch("/profiles/{profile_id}/toggle")
async def toggle_profile(
    profile_id: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    result = await db.execute(select(SchedulerProfile).where(SchedulerProfile.id == profile_id))
    profile = result.scalar_one_or_none()
    if not profile: raise HTTPException(404)
    profile.is_enabled = not profile.is_enabled
    await db.commit()
    await request.app.state.scheduler.reload_from_db()
    return {"is_enabled": profile.is_enabled}
