"""Scheduler router"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import List
from database import get_db
from models import ScheduledTask
from schemas import TaskCreate, TaskOut
from core.security import require_admin

router = APIRouter()


@router.get("/", response_model=List[TaskOut])
async def list_tasks(db: AsyncSession = Depends(get_db), current_user=Depends(require_admin)):
    result = await db.execute(select(ScheduledTask))
    return result.scalars().all()


@router.post("/", response_model=TaskOut)
async def create_task(payload: TaskCreate, db: AsyncSession = Depends(get_db), current_user=Depends(require_admin)):
    task = ScheduledTask(**payload.model_dump())
    db.add(task)
    await db.commit()
    await db.refresh(task)
    return task


@router.patch("/{task_id}/toggle")
async def toggle_task(task_id: str, db: AsyncSession = Depends(get_db), current_user=Depends(require_admin)):
    result = await db.execute(select(ScheduledTask).where(ScheduledTask.id == task_id))
    task = result.scalar_one_or_none()
    if not task:
        raise HTTPException(404)
    task.is_enabled = not task.is_enabled
    await db.commit()
    return {"is_enabled": task.is_enabled}


@router.delete("/{task_id}")
async def delete_task(task_id: str, db: AsyncSession = Depends(get_db), current_user=Depends(require_admin)):
    result = await db.execute(select(ScheduledTask).where(ScheduledTask.id == task_id))
    task = result.scalar_one_or_none()
    if not task:
        raise HTTPException(404)
    await db.delete(task)
    await db.commit()
    return {"message": "削除しました"}
