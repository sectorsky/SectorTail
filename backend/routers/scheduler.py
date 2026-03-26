"""Scheduler router - FIXED: reload tasks into APScheduler after create/toggle/delete"""
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import List
import json
from database import get_db
from models import ScheduledTask
from schemas import TaskCreate, TaskOut
from core.security import require_admin

router = APIRouter()


@router.get("/", response_model=List[TaskOut])
async def list_tasks(
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_admin),
):
    result = await db.execute(select(ScheduledTask).order_by(ScheduledTask.created_at.desc()))
    return result.scalars().all()


@router.post("/", response_model=TaskOut)
async def create_task(
    payload: TaskCreate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_admin),
):
    task = ScheduledTask(**payload.model_dump())
    db.add(task)
    await db.commit()
    await db.refresh(task)

    # スケジューラに即時登録
    if task.is_enabled:
        try:
            sched = request.app.state.scheduler
            payload_dict = json.loads(task.payload) if task.payload else {}
            sched.add_task(
                task_id=task.id,
                cron_expr=task.cron_expression,
                task_type=task.task_type,
                server_id=task.server_id,
                payload=payload_dict,
            )
        except Exception as e:
            pass  # スケジューラ登録失敗はDBには影響しない

    return task


@router.patch("/{task_id}/toggle")
async def toggle_task(
    task_id: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_admin),
):
    result = await db.execute(select(ScheduledTask).where(ScheduledTask.id == task_id))
    task = result.scalar_one_or_none()
    if not task:
        raise HTTPException(404)
    task.is_enabled = not task.is_enabled
    await db.commit()

    sched = request.app.state.scheduler
    if task.is_enabled:
        try:
            payload_dict = json.loads(task.payload) if task.payload else {}
            sched.add_task(
                task_id=task.id,
                cron_expr=task.cron_expression,
                task_type=task.task_type,
                server_id=task.server_id,
                payload=payload_dict,
            )
        except Exception:
            pass
    else:
        sched.remove_task(task.id)

    return {"is_enabled": task.is_enabled}


@router.delete("/{task_id}")
async def delete_task(
    task_id: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_admin),
):
    result = await db.execute(select(ScheduledTask).where(ScheduledTask.id == task_id))
    task = result.scalar_one_or_none()
    if not task:
        raise HTTPException(404)
    await db.delete(task)
    await db.commit()

    # スケジューラからも削除
    try:
        request.app.state.scheduler.remove_task(task_id)
    except Exception:
        pass

    return {"message": "削除しました"}
