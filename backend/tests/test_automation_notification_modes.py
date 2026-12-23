# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Tests proving notification_center_mode affects only the notification center.
JA: notification_center_mode が通知センターの表示だけに影響することの検証。
"""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import database as db_module
import pytest
import pytest_asyncio
from automation_helpers import MANUAL, group, leaf, make_profile
from database import Base
from models import AutomationConfirmation, AutomationExecutionLog, BackupProfile, MinecraftServer, Notification
from services import backup_service, notification_service
from services.automation_engine.state_tracker import AutomationStateTracker
from services.automation_engine.task_handlers import _REGISTRY, TaskExecResult
from services.automation_service import AutomationService
from services.event_bus import event_bus
from services.notification_service import NotificationService
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

MODES = ("always", "on_error", "none")
SRV = "srv-notif"


@pytest_asyncio.fixture
async def env(tmp_path: Path, monkeypatch):
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'modes.db'}")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    monkeypatch.setattr(db_module, "AsyncSessionLocal", sessions)
    async with sessions() as db:
        db.add(MinecraftServer(id=SRV, name=SRV, server_type="paper", port=25565, directory=str(tmp_path)))
        db.add(BackupProfile(id="bp", server_id=SRV, name="World", storage_targets="[]"))
        await db.commit()
    yield sessions, AutomationService(AutomationStateTracker())
    await engine.dispose()
    assert notification_service._deferred == {}, "every hidden notification must be released when its job ends"


async def _run(env, mode: str, *, tasks=None, conditions=None, execution=None):
    sessions, service = env
    async with sessions() as db:
        db.add(
            make_profile(
                "auto",
                MANUAL,
                tasks=tasks or [],
                conditions=conditions,
                execution=execution,
                server_id=SRV,
                notification_center_mode=mode,
            )
        )
        await db.commit()
    outcome = await service.run_now("auto")
    async with sessions() as db:
        notifications = (await db.execute(select(Notification))).scalars().all()
        history = (await db.execute(select(AutomationExecutionLog))).scalars().all()
    return outcome, [(n.type, n.status) for n in notifications], [h.status for h in history]


def _task(monkeypatch, behavior):
    sent: list[str] = []

    async def _handler(ctx):
        sent.append(ctx.task_type)
        if isinstance(behavior, Exception):
            raise behavior
        return TaskExecResult(ok=behavior, message="done" if behavior else "boom")

    monkeypatch.setitem(_REGISTRY, "command", _handler)
    return sent, [{"task_type": "command", "params": {"command": "say hi"}}]


@pytest.mark.asyncio
@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("behavior", [True, False, RuntimeError("crash")], ids=["success", "failure", "exception"])
async def test_run_result_visibility(env, monkeypatch, mode, behavior):
    sent, tasks = _task(monkeypatch, behavior)
    _, notifications, history = await _run(env, mode, tasks=tasks)
    status = "success" if behavior is True else "failed"
    shown = mode == "always" or (mode == "on_error" and status == "failed")
    assert notifications == ([("automation", status)] if shown else [])
    # Outbound actions and history are identical in every mode
    assert sent == ["command"]
    assert history == [status]


@pytest.mark.asyncio
@pytest.mark.parametrize("mode", MODES)
async def test_skipped_runs_are_shown_only_when_always(env, mode):
    unmet = group(leaf("server_state", "maintenance_mode", value=True))
    outcome, notifications, history = await _run(env, mode, conditions=unmet)
    assert outcome["reason"] == "conditions_not_met"
    assert notifications == ([("automation_skipped", "failed")] if mode == "always" else [])
    assert history == ["skipped"]


@pytest.mark.asyncio
@pytest.mark.parametrize("mode", MODES)
async def test_approval_and_message_action_are_always_shown(env, mode):
    message = [{"task_type": "notify", "params": {"title": "Hi", "body": "There", "category": "info"}}]
    outcome, notifications, _ = await _run(env, mode, tasks=message, execution={"require_confirmation": True})
    assert outcome["status"] == "awaiting_confirmation"
    assert notifications == [("automation_confirmation", "running")]

    sessions, service = env
    async with sessions() as db:
        assert (await db.execute(select(AutomationConfirmation.status))).scalars().all() == ["pending"]
        await service.approve_confirmation(db, outcome["confirmation_id"], decided_by="admin")
        await db.commit()
    await asyncio.gather(*service._background_tasks)
    async with sessions() as db:
        kinds = set((await db.execute(select(Notification.type))).scalars().all())
    assert "automation_message" in kinds
    assert ("automation" in kinds) == (mode == "always")


@pytest.mark.asyncio
@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("ok", [True, False], ids=["success", "failure"])
async def test_backup_notification_follows_the_mode(env, monkeypatch, mode, ok):
    seen_ids: list[str] = []

    async def _backup(db, profile, server, notif_id):
        seen_ids.append(notif_id)
        await NotificationService.update(None, notif_id, sub_progress=40, sub_label_key="backup.sub.archiving")
        status = "success" if ok else "failed"
        await NotificationService.update(None, notif_id, status=status, progress=100, message="disk full", clear_sub=True)
        return ok

    monkeypatch.setattr(backup_service, "execute_profile_backup", _backup)
    tasks = [{"task_type": "backup_run_profile", "params": {"profile_id": "bp"}}]
    _, notifications, history = await _run(env, mode, tasks=tasks)
    status = "success" if ok else "failed"
    shown = mode == "always" or (mode == "on_error" and not ok)
    assert sorted(notifications) == ([("automation", status), ("backup", status)] if shown else [])
    assert history == [status]
    # Cancellation is keyed by job ID, so hidden backups still need a real one
    assert seen_ids[0]
    if mode == "on_error" and not ok:
        async with env[0]() as db:
            row = (await db.execute(select(Notification).where(Notification.id == seen_ids[0]))).scalar_one()
        assert (row.message, row.progress, json.loads(row.detail)) == ("disk full", 100, {})


@pytest.mark.asyncio
async def test_hidden_notifications_do_not_reach_realtime_clients(env, monkeypatch):
    published: list[str] = []
    monkeypatch.setattr(event_bus, "publish_sync", lambda channel, name, **kw: published.append(name))
    sessions, _ = env
    async with sessions() as db:
        hidden = await NotificationService.create(db, type="automation", title="t", visibility="none")
        await NotificationService.update(db, hidden.id, progress=50)
        await NotificationService.update(db, hidden.id, status="failed")
        await NotificationService.update(db, hidden.id, progress=99)  # Late progress after the job ended
        assert published == []
        shown = await NotificationService.create(db, type="automation", title="t", visibility="on_error")
        await NotificationService.update(db, shown.id, status="failed")
        assert published == ["notification.upserted"]


@pytest.mark.asyncio
async def test_cancelled_run_closes_its_notification_and_history(env, monkeypatch):
    started = asyncio.Event()

    async def _slow(ctx):
        started.set()
        await asyncio.sleep(60)

    monkeypatch.setitem(_REGISTRY, "command", _slow)
    task = asyncio.create_task(_run(env, "always", tasks=[{"task_type": "command", "params": {"command": "say hi"}}]))
    await asyncio.wait_for(started.wait(), timeout=10)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    async with env[0]() as db:
        assert (await db.execute(select(Notification.status))).scalars().all() == ["cancelled"]
        assert (await db.execute(select(AutomationExecutionLog.status))).scalars().all() == ["aborted"]
