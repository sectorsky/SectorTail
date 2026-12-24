# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Tests for reserved and scheduled world resets: launches, locks, recovery, missed runs, and permissions.
JA: 予約および定時のワールドリセットのテスト。起動経路、排他、復旧、取りこぼし、権限を検証する。
"""

from __future__ import annotations

import asyncio
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
import pytest_asyncio
from core.security import get_current_user, hash_password
from database import Base, get_db
from httpx import ASGITransport, AsyncClient
from main import app
from models import (
    AuditLog,
    AutomationConfirmation,
    AutomationExecutionLog,
    AutomationProfile,
    MinecraftServer,
    Notification,
    Permission,
    User,
    UserPermissionGrant,
    WorldResetJob,
)
from services import backup_runtime, backup_state, lifecycle_guard, mfa_service, world_manager
from services.automation_engine.dry_run_simulator import _simulate_world_reset
from services.automation_engine.task_normalize import normalize_task, validate_task
from services.automation_service import AutomationService
from services.minecraft import (
    BedrockProcess,
    FabricProcess,
    ForgeProcess,
    MinecraftManager,
    MinecraftProcess,
    NeoForgeProcess,
)
from services.minecraft_control import perform_server_restart, perform_server_start
from services.world_reset import engine, service
from services.world_reset.errors import WorldResetError
from services.world_reset.layout import QUARANTINE_DIR
from services.world_reset.options import WorldResetOptions, parse_options
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from tests.automation_helpers import MANUAL, make_profile
from tests.world_reset_helpers import make_server, snapshot

SERVER_ID = "srv"
ALL = ["overworld", "nether", "the_end"]
NEXT_START = {"timing": "next_start"}
CHUNK = "world/region/r.0.0.mca"
AUTO = service.AutomationRef("auto", "Monthly")


def _task(server_id: str | None = SERVER_ID, **params) -> dict:
    base = {"announce_minutes": 0, "targets": ALL}
    return {"task_type": "world_reset", "server_id": server_id, "params": {**base, **params}}


def _options(**params) -> WorldResetOptions:
    return parse_options({"announce_minutes": 0, "targets": ALL, **params}, "vanilla")


@pytest_asyncio.fixture
async def world(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """
    EN: Provide a database and one stopped server whose folder holds a real world layout.
    JA: DB と、実際のワールド構成を持つ停止中のサーバー 1 台を用意する。
    """
    db_engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'world.db'}")
    async with db_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(db_engine, expire_on_commit=False)
    monkeypatch.setattr("database.AsyncSessionLocal", factory)
    root = tmp_path / "server"
    make_server(root, "vanilla_legacy")
    async with factory() as db:
        db.add(
            MinecraftServer(
                id=SERVER_ID, name="srv", server_type="vanilla", port=25998, directory=str(root), eula_accepted=True
            )
        )
        await db.commit()
        server = await db.get(MinecraftServer, SERVER_ID)
    yield SimpleNamespace(db=factory, root=root, server=server)
    MinecraftManager.remove(SERVER_ID)
    await db_engine.dispose()


async def _rows(world, model) -> list:
    async with world.db() as db:
        return list((await db.execute(select(model))).scalars().all())


async def _job(world) -> WorldResetJob:
    (job,) = await _rows(world, WorldResetJob)
    return job


async def _reserve(world, **params) -> None:
    options = _options(**NEXT_START, **params)
    outcome = await service.reserve(world.server, options, AUTO)
    assert outcome.message == "world_reset_reserved"


def _process(world, cls: type[MinecraftProcess] = MinecraftProcess, spawned: bool = True) -> MinecraftProcess:
    """
    EN: Build a managed process whose spawn step is replaced, leaving the shared launch entry point intact.
    JA: 共通の起動入口はそのまま残し、プロセス生成だけを置き換えた管理対象プロセスを作る。
    """
    if cls is BedrockProcess:
        process = BedrockProcess(SERVER_ID, str(world.root))
    else:
        process = cls(SERVER_ID, str(world.root), "server.jar", "java", "1G", "1G", "")

    async def launch() -> bool:
        process.status = "running" if spawned else "crashed"
        return spawned

    process._launch = AsyncMock(side_effect=launch)  # type: ignore[method-assign]
    MinecraftManager.set(SERVER_ID, process)
    return process


# ---------------------------------------------------------------------------
# EN: Launches
# JA: 起動
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "cls", [MinecraftProcess, BedrockProcess, FabricProcess, ForgeProcess, NeoForgeProcess], ids=lambda c: c.__name__
)
async def test_every_process_type_resets_right_before_launch(world, cls):
    await _reserve(world)
    process = _process(world, cls)
    seen = []
    process._launch.side_effect = lambda: seen.append((world.root / CHUNK).exists()) or True
    assert await process.start()
    assert seen == [False]
    job = await _job(world)
    assert (job.status, bool(job.backup_filename)) == ("succeeded", True)
    assert not (world.root / QUARANTINE_DIR).exists()
    assert (await _rows(world, Notification))[-1].status == "success"

    (world.root / CHUNK).parent.mkdir()
    (world.root / CHUNK).write_bytes(b"new world")
    assert await process.start()
    assert (world.root / CHUNK).read_bytes() == b"new world"


@pytest.mark.asyncio
async def test_launch_without_reservation_changes_nothing(world):
    before = snapshot(world.root)
    assert await _process(world).start()
    assert snapshot(world.root) == before


@pytest.mark.asyncio
@pytest.mark.parametrize("missing", ["region", "level.dat"])
async def test_empty_world_never_blocks_a_launch_or_stops_a_server(world, control, missing):
    for path in world.root.rglob(missing):
        for item in [*path.iterdir()] if path.is_dir() else [path]:
            item.unlink()
    for path in [*world.root.rglob(missing)] if missing == "region" else []:
        path.rmdir()
    before = snapshot(world.root)
    await _reserve(world)
    assert await _process(world).start()
    assert ((await _job(world)).status, snapshot(world.root)) == ("succeeded", before)
    assert "world_reset_empty" in (await _rows(world, Notification))[-1].message

    outcome = await service.run_scheduled(world.server, _options(), AUTO, manual=True)
    assert (outcome.ok, outcome.message, control) == (True, "world_reset_empty", [])


@pytest.mark.asyncio
async def test_crash_recovery_keeps_the_reservation(world):
    await _reserve(world)
    process = _process(world)
    process.status = "crashed"
    process._get_crash_restart_policy = AsyncMock(return_value=(True, 3, 0))  # type: ignore[method-assign]
    await process._auto_restart_after_crash(1)
    process._launch.assert_awaited_once()
    assert (world.root / CHUNK).exists()
    assert (await _job(world)).status == "pending"


@pytest.mark.asyncio
@pytest.mark.parametrize("operation", [perform_server_start, perform_server_restart])
async def test_control_service_launches_reset_and_report_refusals(world, operation, monkeypatch):
    monkeypatch.setattr("services.minecraft_control.validate_server_startable", lambda _server: None)
    monkeypatch.setattr("services.server_lifecycle_service.find_first_busy_port", lambda _ports: None)
    process = _process(world)
    MinecraftManager.remove(SERVER_ID)
    monkeypatch.setattr("services.minecraft_control.build_process_for_server", AsyncMock(return_value=process))
    monkeypatch.setattr(engine.shutil, "disk_usage", lambda _path: SimpleNamespace(free=0))
    await _reserve(world)
    async with world.db() as db:
        refused = await operation(db, SERVER_ID, unattended=True)
    assert (refused.ok, refused.message) == (False, "world_reset_start_reset_failed")
    MinecraftManager.remove(SERVER_ID)
    monkeypatch.setattr(engine.shutil, "disk_usage", lambda _path: SimpleNamespace(free=10**12))
    async with world.db() as db:
        assert (await operation(db, SERVER_ID, unattended=True)).ok
    assert not (world.root / CHUNK).exists()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("policy", "started", "status", "message"),
    [("block", False, "pending", "failed_blocked"), ("start", True, "failed", "failed_started")],
)
async def test_failure_policy_before_launch(world, policy, started, status, message, monkeypatch):
    await _reserve(world, on_start_failure=policy)
    before = snapshot(world.root)
    monkeypatch.setattr(engine.shutil, "disk_usage", lambda _path: SimpleNamespace(free=0))
    process = _process(world)
    assert await process.start() is started
    assert process.last_start_error == ("" if started else service.START_RESET_FAILED)
    assert process.status == ("running" if started else "stopped")
    job = await _job(world)
    assert (job.status, job.error_code) == (status, "insufficient_space")
    assert snapshot(world.root) == before
    notice = (await _rows(world, Notification))[-1]
    assert message in notice.message and "insufficient_space" in notice.message


@pytest.mark.asyncio
async def test_broken_rollback_blocks_launch_even_when_starting_is_preferred(world, monkeypatch):
    await _reserve(world, on_start_failure="start")

    def broken(*_args, **_kwargs):
        raise WorldResetError("rollback_failed", world_intact=False)

    monkeypatch.setattr(engine, "execute_reset", broken)
    process = _process(world)
    assert not await process.start()
    process._launch.assert_not_awaited()
    assert process.last_start_error == service.START_ROLLBACK_FAILED

    journal = world.root / QUARANTINE_DIR / "x" / "journal.json"
    journal.parent.mkdir(parents=True)
    journal.write_text("{broken", encoding="utf-8")
    assert not await process.start(crash_recovery=True)
    process._launch.assert_not_awaited()


@pytest.mark.asyncio
async def test_launch_is_refused_while_the_world_or_backup_is_busy(world):
    process = _process(world)
    async with service.world_lock(SERVER_ID):
        assert not await process.start()
    assert process.last_start_error == service.START_WORLD_BUSY

    async with backup_state.hold_lock(SERVER_ID):
        backup = asyncio.create_task(asyncio.sleep(0))
        await backup
    await _reserve(world)
    release = asyncio.Event()

    async def other_backup() -> None:
        async with backup_state.hold_lock(SERVER_ID):
            await release.wait()

    running = asyncio.create_task(other_backup())
    await asyncio.sleep(0)
    assert not await process.start()
    assert process.last_start_error == service.START_BACKUP_RUNNING
    release.set()
    await running
    assert await process.start()


@pytest.mark.asyncio
async def test_backup_hook_can_start_a_reserved_server_without_deadlock(world):
    await _reserve(world)
    process = _process(world)
    async with backup_state.hold_lock(SERVER_ID):
        await asyncio.wait_for(backup_runtime.execute_tasks(process, [{"type": "start_server"}]), timeout=20)
    process._launch.assert_awaited_once()
    assert (await _job(world)).status == "succeeded"


@pytest.mark.asyncio
async def test_lock_ownership_does_not_leak_into_surviving_tasks(world):
    checked = asyncio.Event()

    async def later() -> bool:
        await checked.wait()
        return backup_state.holds_lock(SERVER_ID)

    async with backup_state.hold_lock(SERVER_ID):
        assert backup_state.holds_lock(SERVER_ID)
        survivor = asyncio.create_task(later())
    async with backup_state.hold_lock(SERVER_ID):
        checked.set()
        assert await survivor is False


@pytest.mark.asyncio
async def test_simultaneous_launches_reset_once(world):
    await _reserve(world)
    process = _process(world)
    results = await asyncio.gather(process.start(), process.start(), process.start())
    assert results.count(True) == 1
    process._launch.assert_awaited_once()
    assert len(await _rows(world, WorldResetJob)) == 1


@pytest.mark.asyncio
async def test_second_request_does_not_disturb_a_launch_in_progress(world, monkeypatch):
    await _reserve(world)
    process = _process(world)
    entered, release = asyncio.Event(), asyncio.Event()
    real = service._reset_files

    async def slow(*args):
        entered.set()
        await release.wait()
        return await real(*args)

    monkeypatch.setattr(service, "_reset_files", slow)
    first = asyncio.create_task(process.start())
    await entered.wait()
    assert not await process.start()
    assert process.status == "starting"
    release.set()
    assert await first
    assert process.status == "running"


@pytest.mark.asyncio
async def test_force_kill_during_preparation_prevents_the_launch(world, monkeypatch):
    await _reserve(world)
    process = _process(world)
    real = service._reset_files

    async def killed_meanwhile(*args):
        await process.force_kill()
        return await real(*args)

    monkeypatch.setattr(service, "_reset_files", killed_meanwhile)
    assert not await process.start()
    assert process.last_start_error == service.START_CANCELLED
    process._launch.assert_not_awaited()


@pytest.mark.asyncio
async def test_cancelled_caller_does_not_release_locks_early(world, monkeypatch):
    await _reserve(world)
    process = _process(world)
    entered, release = asyncio.Event(), asyncio.Event()
    real = service._reset_files

    async def slow(*args):
        entered.set()
        await release.wait()
        return await real(*args)

    monkeypatch.setattr(service, "_reset_files", slow)
    launch = asyncio.create_task(process.start())
    await entered.wait()
    launch.cancel()
    await asyncio.sleep(0.05)
    assert not launch.done() and service.world_lock(SERVER_ID).locked()
    release.set()
    with pytest.raises(asyncio.CancelledError):
        await launch
    assert not service.world_lock(SERVER_ID).locked()
    assert (await _job(world)).status == "succeeded"


# ---------------------------------------------------------------------------
# EN: Reservations
# JA: 予約
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_repeated_reservations_stay_one_and_use_the_newest_settings(world):
    await _reserve(world)
    await _reserve(world, mode="recreate")
    job = await _job(world)
    assert json.loads(job.options_json)["mode"] == "recreate"
    async with world.db() as db:
        db.add(WorldResetJob(server_id=SERVER_ID, timing="scheduled", status="running"))
        with pytest.raises(IntegrityError):
            await db.commit()


@pytest.mark.asyncio
async def test_cancelled_reservation_is_not_consumed(world):
    await _reserve(world)
    async with world.db() as db:
        await service.cancel_reservation(db, world.server, None)
        with pytest.raises(WorldResetError) as caught:
            await service.cancel_reservation(db, world.server, None)
    assert caught.value.code == "no_reservation"
    assert await _process(world).start()
    assert (world.root / CHUNK).exists()
    actions = {row.action for row in await _rows(world, AuditLog)}
    assert {"world.reset.reserved", "world.reset.cancelled"} <= actions


# ---------------------------------------------------------------------------
# EN: Scheduled runs
# JA: 定時実行
# ---------------------------------------------------------------------------


@pytest.fixture
def control(world, monkeypatch: pytest.MonkeyPatch):
    """
    EN: Record lifecycle calls made by a scheduled run and check the world at each of them.
    JA: 定時実行によるライフサイクル操作を記録し、その時点のワールドの状態も確認する。
    """
    calls: list[tuple[str, bool]] = []

    async def stop(_db, _sid):
        calls.append(("stop", (world.root / CHUNK).exists()))
        process = MinecraftManager.get(SERVER_ID)
        if process is not None:
            process.status = "stopped"
        return SimpleNamespace(ok=True, message="stopped")

    async def start(_db, _sid, *, unattended=False):
        assert unattended
        calls.append(("start", (world.root / CHUNK).exists()))
        return SimpleNamespace(ok=True, message="started")

    monkeypatch.setattr("services.minecraft_control.perform_server_stop", stop)
    monkeypatch.setattr("services.minecraft_control.perform_server_start", start)
    return calls


def _running(world) -> MinecraftProcess:
    process = _process(world)
    process.status = "running"
    process.send_command = AsyncMock(return_value=True)  # type: ignore[method-assign]
    return process


@pytest.mark.asyncio
@pytest.mark.parametrize("running", [True, False])
async def test_scheduled_run_restores_the_previous_running_state(world, control, running):
    if running:
        _running(world)
    outcome = await service.run_scheduled(world.server, _options(), AUTO)
    assert outcome.ok, outcome
    assert control == ([("stop", True), ("start", False)] if running else [("stop", True)])
    assert (await _job(world)).status == "succeeded"


@pytest.mark.asyncio
async def test_problems_are_found_before_the_server_is_stopped(world, control):
    process = _running(world)
    options = _options(announce_minutes=1, targets=["world:gone"])
    outcome = await service.run_scheduled(world.server, options, AUTO)
    assert (outcome.ok, outcome.message, control) == (False, "world_reset_target_missing", [])
    process.send_command.assert_not_awaited()
    assert process.status == "running"


@pytest.mark.asyncio
async def test_server_comes_back_with_its_old_world_when_the_reset_fails(world, control, monkeypatch):
    _running(world)
    before = snapshot(world.root)
    monkeypatch.setattr(engine, "create_backup", lambda *_a: (_ for _ in ()).throw(WorldResetError("backup_failed")))
    outcome = await service.run_scheduled(world.server, _options(), AUTO)
    assert (outcome.ok, outcome.message) == (False, "world_reset_backup_failed")
    assert control == [("stop", True), ("start", True)]
    assert snapshot(world.root) == before
    assert (await _rows(world, Notification))[-1].status == "failed"


@pytest.mark.asyncio
async def test_failed_timed_run_gives_the_reservation_back(world, control):
    await _reserve(world, mode="recreate")
    outcome = await service.run_scheduled(world.server, _options(targets=["world:gone"]), AUTO)
    assert not outcome.ok
    jobs = {job.status: json.loads(job.options_json)["mode"] for job in await _rows(world, WorldResetJob)}
    assert jobs == {"failed": "terrain", "pending": "recreate"}
    assert (await service.run_scheduled(world.server, _options(), AUTO)).ok
    assert "pending" not in {job.status for job in await _rows(world, WorldResetJob)}


@pytest.mark.asyncio
async def test_players_are_warned_until_the_stop(world, control, monkeypatch):
    slept: list[float] = []

    async def fake_sleep(seconds: float) -> None:
        slept.append(seconds)

    monkeypatch.setattr(service.asyncio, "sleep", fake_sleep)
    process = _running(world)
    await service._announce(process, 6)
    assert sum(slept) == 360
    messages = [call.args[0] for call in process.send_command.await_args_list]
    assert len(messages) == 5 and all(item.startswith("say ") for item in messages)


@pytest.mark.asyncio
async def test_automation_cannot_reset_in_a_loop(world, control):
    options = _options()
    assert (await service.run_scheduled(world.server, options, AUTO)).ok
    for call in (service.run_scheduled, service.reserve):
        outcome = await call(world.server, options, AUTO)
        assert (outcome.ok, outcome.skipped, outcome.message) == (True, True, "world_reset_too_soon")
    (world.root / CHUNK).parent.mkdir()
    (world.root / CHUNK).write_bytes(b"x")
    assert not (await service.run_scheduled(world.server, options, AUTO, manual=True)).skipped


@pytest.mark.asyncio
async def test_only_automated_backups_are_pruned(world):
    folder = Path(world_manager._get_reset_backup_dir())
    folder.mkdir(parents=True)
    manual = {f"{SERVER_ID}_overworld_2026010{i}_000000.zip" for i in range(1, 5)}
    other = {"srv2_auto_terrain_20260101_000000.zip", f"{SERVER_ID}_pre_restore_auto_terrain_20260101_000000.zip"}
    automated = [f"{SERVER_ID}_auto_{m}_2026010{i}_000000.zip" for i, m in enumerate(["terrain", "recreate"] * 2, 1)]
    for name in (*manual, *other, *automated):
        (folder / name).write_bytes(b"zip")
    assert service._prune_backups(SERVER_ID, 2) == 2
    assert {path.name for path in folder.iterdir()} == manual | other | set(automated[2:])


# ---------------------------------------------------------------------------
# EN: Recovery after a crash of SectorTail
# JA: SectorTail の異常終了からの復旧
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("timing", "completed", "status"),
    [("next_start", False, "pending"), ("scheduled", False, "failed"), ("next_start", True, "succeeded")],
)
async def test_interrupted_job_is_settled_on_boot(world, timing, completed, status):
    async with world.db() as db:
        db.add(WorldResetJob(id="job", server_id=SERVER_ID, timing=timing, status="running"))
        await db.commit()
    if completed:
        engine.execute_reset(
            engine.build_plan(world.server, targets=("overworld",)),
            server_id=SERVER_ID,
            job_id="job",
            label="auto_terrain",
            backup_dir=None,
            keep_marker=True,
        )
    assert await service.recover_on_boot() == 1
    assert (await _job(world)).status == status
    assert await service.recover_on_boot() == 0


# ---------------------------------------------------------------------------
# EN: Automation service
# JA: オートメーションサービス
# ---------------------------------------------------------------------------

_MONTH_END = {"type": "schedule", "kind": "cron", "cron": "0 3 L * *", "timezone": "UTC"}


async def _add_profile(world, trigger: dict, checked_at: datetime | None, **options) -> None:
    async with world.db() as db:
        profile = make_profile("auto", trigger, server_id=SERVER_ID, **options)
        profile.schedule_checked_at = checked_at
        db.add(profile)
        await db.commit()


@pytest.mark.asyncio
async def test_missed_reservation_is_made_up_once_without_other_actions(world):
    hourly = {"type": "schedule", "kind": "cron", "cron": "0 * * * *", "timezone": "UTC"}
    tasks = [{"task_type": "script", "params": {"script": "exit 1"}}, _task(**NEXT_START)]
    await _add_profile(world, hourly, datetime.now(timezone.utc) - timedelta(days=3), tasks=tasks)
    automation = AutomationService()
    assert await automation.recover_missed_world_resets() == 1
    assert (await _job(world)).status == "pending"
    assert len(json.loads((await _rows(world, AutomationExecutionLog))[0].task_results_json)) == 1
    assert await automation.recover_missed_world_resets() == 0


@pytest.mark.asyncio
async def test_missed_timed_reset_is_only_reported(world):
    once = {"type": "schedule", "kind": "once", "run_at": "2026-01-01T00:00:00+00:00"}
    checked = datetime(2025, 12, 31, tzinfo=timezone.utc)
    execution = {"require_confirmation": True}
    await _add_profile(world, once, checked, tasks=[_task()], execution=execution, notification_center_mode="none")
    before = snapshot(world.root)
    assert await AutomationService().recover_missed_world_resets() == 1
    assert snapshot(world.root) == before
    assert await _rows(world, WorldResetJob) == []
    assert await _rows(world, AutomationConfirmation) == []
    assert "world_reset_missed" in (await _rows(world, Notification))[0].message


@pytest.mark.parametrize(
    ("checked", "now", "missed"),
    [
        ("2026-02-28T02:00", "2026-02-28T04:00", True),
        ("2026-02-28T03:00", "2026-03-31T02:59", False),
        ("2026-04-01T00:00", "2026-05-01T00:00", True),
        (None, "2026-05-01T00:00", False),
    ],
)
def test_missed_detection_handles_month_end(checked, now, missed):
    def parse(value):
        return datetime.fromisoformat(value).replace(tzinfo=timezone.utc) if value else None

    profile = make_profile("auto", _MONTH_END)
    profile.schedule_checked_at = parse(checked)
    assert AutomationService()._missed_since(profile, parse(now), "UTC") is missed


@pytest.mark.asyncio
async def test_run_through_the_automation_engine(world, control):
    await _add_profile(world, MANUAL, None, tasks=[_task()])
    result = await AutomationService().run_now("auto")
    assert result["status"] == "success"
    assert result["results"][0]["message"] == "world_reset_done"
    assert not (world.root / CHUNK).exists()


def test_reset_action_never_retries_or_times_out():
    task = normalize_task({**_task(), "retry_count": 5, "timeout_seconds": 1})
    assert (task["retry_count"], task["timeout_seconds"]) == (0, 0)
    assert validate_task(task) == (True, None)
    bad = normalize_task(_task(backup_enabled=False))
    assert validate_task(bad) == (False, "world_reset_backup_ack_required")


@pytest.mark.asyncio
async def test_dry_run_reports_without_touching_files(world):
    before = snapshot(world.root)
    ok, message, preview = await _simulate_world_reset({"targets": ALL}, world.server)
    assert (ok, message) == (True, "simulated_world_reset_no_io")
    assert "world/region" in preview["removed_paths"]
    assert snapshot(world.root) == before
    assert not Path(world_manager._get_reset_backup_dir()).exists()


# ---------------------------------------------------------------------------
# EN: API
# JA: API
# ---------------------------------------------------------------------------


@pytest_asyncio.fixture
async def api(world, monkeypatch: pytest.MonkeyPatch):
    """
    EN: Provide a client acting as a non-admin user whose server permissions can be replaced.
    JA: サーバー権限を差し替えられる非管理者として動作するクライアントを提供する。
    """
    async with world.db() as db:
        user = User(username="operator", hashed_password=hash_password("pw"), role="user", is_active=True)
        db.add_all([user, MinecraftServer(id="other", name="other", server_type="bedrock", directory=str(world.root))])
        await db.commit()

    async def grant(*keys: str) -> None:
        async with world.db() as db:
            for key in keys:
                permission = Permission(key=key)
                db.add(permission)
                await db.flush()
                db.add(UserPermissionGrant(user_id=user.id, permission_id=permission.id, server_id=SERVER_ID))
            await db.commit()

    async def _db():
        async with world.db() as db:
            yield db

    app.dependency_overrides[get_db] = _db
    app.dependency_overrides[get_current_user] = lambda: user
    run_now = AsyncMock(return_value={"status": "success"})
    automation = SimpleNamespace(reload_from_db=AsyncMock(), run_now=run_now, run_in_background=_close_and_queue)
    monkeypatch.setattr(app.state, "automation", automation, raising=False)
    token, _ = mfa_service.create_reauth_token("operator")
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        yield SimpleNamespace(client=client, grant=grant, user=user, reauth={"X-Reauth-Token": token})
    app.dependency_overrides.pop(get_db, None)
    app.dependency_overrides.pop(get_current_user, None)


def _close_and_queue(run) -> dict:
    run.close()
    return {"status": "queued"}


def _payload(**overrides) -> dict:
    return {"name": "Monthly", "trigger": MANUAL, "tasks": [_task()], "is_enabled": True, **overrides}


@pytest.mark.asyncio
async def test_saving_a_reset_needs_both_permissions_and_reauthentication(world, api):
    url = f"/api/automations?server_id={SERVER_ID}"
    await api.grant("server.automation.write", "server.automation.execute", "server.automation.read")
    denied = await api.client.post(url, json=_payload(), headers=api.reauth)
    assert (denied.status_code, "server.settings.write" in denied.json()["detail"]) == (403, True)

    await api.grant("server.settings.write")
    unconfirmed = await api.client.post(url, json=_payload())
    assert (unconfirmed.status_code, unconfirmed.json()["detail"]) == (403, "i18n:auth.reauth_required")
    imported = await api.client.post(f"/api/automations/import?server_id={SERVER_ID}", json={**_payload(), "format_version": 2})
    assert imported.json()["detail"] == "i18n:auth.reauth_required"
    assert await _rows(world, AutomationProfile) == []

    created = await api.client.post(url, json=_payload(), headers=api.reauth)
    assert created.status_code == 200, created.text
    base = f"/api/automations/{created.json()['id']}"
    for method, path, body in (
        ("PATCH", base, _payload(name="x")),
        ("POST", f"{base}/duplicate", None),
        ("POST", f"{base}/run-now", {"run_mode": "manual"}),
    ):
        assert (await api.client.request(method, path, json=body)).json()["detail"] == "i18n:auth.reauth_required"
        assert (await api.client.request(method, path, json=body, headers=api.reauth)).status_code == 200, path

    assert (await api.client.patch(f"{base}/toggle")).json() == {"is_enabled": False}
    assert (await api.client.patch(f"{base}/toggle")).status_code == 403
    assert (await api.client.patch(f"{base}/toggle", headers=api.reauth)).json() == {"is_enabled": True}
    assert (await api.client.delete(base)).status_code == 200


@pytest.mark.asyncio
async def test_approval_needs_the_same_checks(world, api, monkeypatch):
    await _add_profile(world, MANUAL, None, tasks=[_task()])
    now = datetime.now(timezone.utc)
    async with world.db() as db:
        db.add(
            AutomationConfirmation(
                id="conf",
                profile_id="auto",
                server_id=SERVER_ID,
                status="pending",
                requested_at=now,
                expires_at=now + timedelta(minutes=5),
            )
        )
        await db.commit()
    url = "/api/automations/confirmations/conf/approve"
    await api.grant("server.automation.execute")
    assert "server.settings.write" in (await api.client.post(url, headers=api.reauth)).json()["detail"]
    await api.grant("server.settings.write")
    assert (await api.client.post(url)).json()["detail"] == "i18n:auth.reauth_required"


@pytest.mark.asyncio
async def test_invalid_or_foreign_settings_are_rejected_on_save(world, api):
    await api.grant("server.automation.write", "server.settings.write")
    url = f"/api/automations?server_id={SERVER_ID}"
    for task, status in (
        (_task(targets=[]), 400),
        ({"task_type": "world_reset", "server_id": SERVER_ID, "params": {}}, 400),
        (_task(targets=["world:../../etc"]), 400),
        (_task(backup_enabled=False), 400),
        (_task(mode="recreate", seed_mode="fixed", seed="a=b"), 400),
        (_task("other"), 403),
    ):
        response = await api.client.post(url, json=_payload(tasks=[task]), headers=api.reauth)
        assert response.status_code == status, (task, response.text)
    assert await _rows(world, AutomationProfile) == []


@pytest.mark.asyncio
async def test_overview_targets_and_cancellation(world, api):
    base = f"/api/servers/{SERVER_ID}/world"
    assert (await api.client.get(f"{base}/reset-jobs")).status_code == 403
    await api.grant("server.settings.read", "server.automation.read")
    trigger = {"type": "schedule", "kind": "cron", "cron": "0 3 1 * *", "timezone": "UTC"}
    await _add_profile(world, trigger, None, tasks=[_task(**NEXT_START)])
    await _reserve(world)

    targets = (await api.client.get(f"{base}/reset-targets")).json()
    assert [item["id"] for item in targets["targets"]] == ["overworld", "nether", "the_end"]
    overview = (await api.client.get(f"{base}/reset-jobs")).json()
    assert overview["active"]["status"] == "pending"
    assert overview["active"]["created_at"].endswith(("Z", "+00:00"))
    assert overview["planned"][0]["next_run"] and overview["planned"][0]["timing"] == "next_start"

    assert (await api.client.delete(f"{base}/reset-jobs/active")).status_code == 403
    await api.grant("server.settings.write")
    assert (await api.client.delete(f"{base}/reset-jobs/active")).status_code == 200
    assert (await api.client.delete(f"{base}/reset-jobs/active")).status_code == 404
    async with world.db() as db:
        db.add(WorldResetJob(server_id=SERVER_ID, timing="scheduled", status="running"))
        await db.commit()
    assert (await api.client.delete(f"{base}/reset-jobs/active")).status_code == 409
    assert (await api.client.get("/api/servers/other/world/reset-jobs")).status_code == 403


@pytest.mark.asyncio
async def test_manual_start_with_reservation_continues_in_the_background(world, api, monkeypatch):
    from routers import servers

    await api.grant("server.lifecycle.start")
    await _reserve(world)
    monkeypatch.setattr(servers, "_assert_server_startable", lambda _server: None)
    monkeypatch.setattr("services.server_lifecycle_service.find_first_busy_port", lambda _ports: None)
    launched = AsyncMock(return_value=SimpleNamespace(ok=True, message="started"))
    monkeypatch.setattr("services.minecraft_control.perform_server_start", launched)
    response = await api.client.post(f"/api/servers/{SERVER_ID}/start")
    assert (response.status_code, response.json()["background"]) == (200, True)
    assert (await api.client.post(f"/api/servers/{SERVER_ID}/start")).status_code in (200, 409)
    await asyncio.gather(*servers._BACKGROUND_LAUNCHES)
    launched.assert_awaited()
    lifecycle_guard.release(lifecycle_guard.claim(SERVER_ID, lifecycle_guard.STARTING))


@pytest.mark.asyncio
async def test_manual_reset_is_refused_during_a_launch_or_backup(world, api):
    await api.grant("server.settings.write")
    url = f"/api/servers/{SERVER_ID}/world/reset-dimension"
    for lock in (service.world_lock(SERVER_ID), backup_state.get_lock(SERVER_ID)):
        async with lock:
            assert (await api.client.post(url, json={"dimension_id": "nether"})).status_code == 409
    assert (await api.client.post(url, json={"dimension_id": "nether"})).status_code == 200


# ---------------------------------------------------------------------------
# EN: Migration
# JA: マイグレーション
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_existing_database_is_upgraded_repeatedly(tmp_path: Path):
    from database import _run_migrations

    db_engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'legacy.db'}")
    try:
        async with db_engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
            await conn.execute(text("DROP TABLE world_reset_jobs"))
            await conn.execute(text("ALTER TABLE automation_profiles DROP COLUMN schedule_checked_at"))
            for _ in range(2):
                await conn.run_sync(Base.metadata.create_all)
                await _run_migrations(conn)
            columns = {r[1] for r in await conn.execute(text("PRAGMA table_info(automation_profiles)"))}
            index = await conn.scalar(text("SELECT sql FROM sqlite_master WHERE name='uq_world_reset_jobs_active'"))
        assert "schedule_checked_at" in columns
        assert "WHERE" in index and "pending" in index
    finally:
        await db_engine.dispose()


