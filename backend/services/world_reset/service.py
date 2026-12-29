# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Automated world reset jobs: reservations, scheduled runs, launch preparation, and crash recovery.
JA: 自動ワールドリセットのジョブ管理。予約、定時実行、起動前の処理、異常終了後の復旧を担う。

EN: Lock order is always the per-server backup lock first and the world lock second. A launch already holds the
    world lock, so it never waits for the backup lock and refuses instead.
JA: ロックは必ず「サーバー単位のバックアップロック → ワールドロック」の順に取得する。起動処理はワールドロックを
    先に保持しているため、バックアップロックを待たずに起動を断る。
"""

from __future__ import annotations

import asyncio
import json
import os
import re
import uuid
from contextlib import nullcontext
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Awaitable, Optional, TypeVar

import database
from core.i18n_helper import _i18n_param
from core.logging import get_logger
from models import MinecraftServer, WorldResetJob
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError

from services import audit_service, lifecycle_guard
from services.backup_state import get_lock, hold_lock, holds_lock
from services.i18n_helper import translate
from services.notification_service import NotificationService
from services.world_reset import engine
from services.world_reset.errors import WorldResetError
from services.world_reset.layout import QUARANTINE_DIR
from services.world_reset.options import ON_FAILURE_START, TIMING_NEXT_START, WorldResetOptions

logger = get_logger("app.world_reset")

STATUS_PENDING = "pending"
STATUS_RUNNING = "running"
STATUS_SUCCEEDED = "succeeded"
STATUS_FAILED = "failed"
STATUS_CANCELLED = "cancelled"
ACTIVE_STATUSES = (STATUS_PENDING, STATUS_RUNNING)

# EN: An automation reacting to a server start would otherwise reset, restart, and trigger itself forever.
# JA: サーバーの起動に反応するオートメーションが、リセットと再起動を無限に繰り返すことを防ぐ。
MIN_INTERVAL = timedelta(hours=1)
HISTORY_LIMIT = 50
_BACKUP_WAIT_SECONDS = 1800
_BACKUP_POLL_SECONDS = 2.0
_ANNOUNCE_MARKS = (300, 60, 30, 10)

# EN: Reasons for refusing a launch, translated from api.world_reset.start.*.
# JA: 起動を断る理由。api.world_reset.start.* で翻訳する。
START_WORLD_BUSY = "world_busy"
START_BACKUP_RUNNING = "backup_running"
START_RESET_FAILED = "reset_failed"
START_ROLLBACK_FAILED = "rollback_failed"
START_CANCELLED = "cancelled"
START_RESTORE_INCOMPLETE = "restore_incomplete"

# EN: Nothing to erase is not a failure: nobody visited since the last reset, or the world was never created.
#     Treating it as one would keep the server from starting.
# JA: 消去するものがない状態は失敗ではない。前回のリセット後に誰も訪れていないか、ワールドが未生成の場合に起こる。
#     失敗として扱うと、サーバーが起動できなくなる。
_ALREADY_EMPTY = frozenset({"nothing_to_reset", "world_not_found"})

_world_locks: dict[str, asyncio.Lock] = {}
_T = TypeVar("_T")


@dataclass
class ResetOutcome:
    """
    EN: Result reported back to the automation action.
    JA: オートメーションのアクションへ返す結果。
    """

    ok: bool
    message: str
    skipped: bool = False
    detail: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class AutomationRef:
    """
    EN: Identity of the automation that requested a reset.
    JA: リセットを要求したオートメーションの識別情報。
    """

    id: Optional[str] = None
    name: str = ""


def world_lock(server_id: str) -> asyncio.Lock:
    """
    EN: Return the lock shared by launches, resets, restores, and world imports of one server.
    JA: 同一サーバーの起動・リセット・復元・ワールド取り込みで共有するロックを返す。
    """
    return _world_locks.setdefault(server_id, asyncio.Lock())


def _label(server: MinecraftServer) -> str:
    return (server.display_name or server.name or str(server.id)).strip()


def as_utc(value: Optional[datetime]) -> Optional[datetime]:
    """
    EN: Attach UTC to timestamps, which SQLite returns without a time zone.
    JA: SQLite がタイムゾーンなしで返す日時に UTC を付与する。
    """
    if value is None:
        return None
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


def _backup_dir() -> str:
    from services.world_manager import _get_reset_backup_dir

    return _get_reset_backup_dir()


def build_plan(server: Any, options: WorldResetOptions) -> engine.ResetPlan:
    """
    EN: Resolve the paths an automated reset would change and check the backup volume. Nothing is modified.
    JA: 自動リセットで変更するパスを確定し、退避先の空き容量を確認する。何も変更しない。
    """
    plan = engine.build_plan(
        server,
        mode=options.mode,
        targets=tuple(options.targets),
        seed_mode=options.seed_mode,
        seed=options.seed,
        keep_player_data=options.keep_player_data,
        keep_packs=options.keep_packs,
    )
    if options.backup_enabled:
        engine.ensure_backup_space(plan, _backup_dir())
    return plan


# ---------------------------------------------------------------------------
# EN: Job records
# JA: ジョブの記録
# ---------------------------------------------------------------------------


async def get_active_job(db: Any, server_id: str) -> Optional[WorldResetJob]:
    """
    EN: Return the reservation or running reset of a server.
    JA: サーバーの予約、または実行中のリセットを返す。
    """
    stmt = select(WorldResetJob).where(
        WorldResetJob.server_id == server_id, WorldResetJob.status.in_(ACTIVE_STATUSES)
    )
    return (await db.execute(stmt)).scalar_one_or_none()


async def has_reservation(db: Any, server_id: str) -> bool:
    """
    EN: Return whether the next launch of the server would reset its world.
    JA: 次の起動時にワールドのリセットが行われるかを返す。
    """
    job = await get_active_job(db, server_id)
    return job is not None and job.status == STATUS_PENDING


async def list_jobs(db: Any, server_id: str, limit: int = 10) -> list[WorldResetJob]:
    """
    EN: Return finished resets of a server, newest first.
    JA: サーバーの終了済みリセットを新しい順に返す。
    """
    stmt = (
        select(WorldResetJob)
        .where(WorldResetJob.server_id == server_id, WorldResetJob.status.not_in(ACTIVE_STATUSES))
        .order_by(WorldResetJob.created_at.desc(), WorldResetJob.id.desc())
        .limit(max(1, min(limit, HISTORY_LIMIT)))
    )
    return list((await db.execute(stmt)).scalars().all())


async def _reset_recently(db: Any, server_id: str) -> bool:
    stmt = (
        select(WorldResetJob.finished_at)
        .where(WorldResetJob.server_id == server_id, WorldResetJob.status == STATUS_SUCCEEDED)
        .order_by(WorldResetJob.finished_at.desc())
        .limit(1)
    )
    finished = as_utc((await db.execute(stmt)).scalar_one_or_none())
    return finished is not None and datetime.now(timezone.utc) - finished < MIN_INTERVAL


async def _claim_job(
    server_id: str, options: WorldResetOptions, automation: AutomationRef, status: str
) -> WorldResetJob:
    """
    EN: Create the single active job, or take over an existing reservation with the newest settings.
    JA: 1 件だけ許されるジョブを作成する。既に予約があれば、最新の設定で引き継ぐ。
    """
    now = datetime.now(timezone.utc)
    async with database.AsyncSessionLocal() as db:
        job = await get_active_job(db, server_id)
        if job is not None and job.status == STATUS_RUNNING:
            raise WorldResetError("already_running")
        if job is None:
            job = WorldResetJob(id=str(uuid.uuid4()), server_id=server_id, created_at=now)
            db.add(job)
        job.automation_id = automation.id
        job.automation_name = automation.name[:128]
        job.timing = options.timing
        job.status = status
        job.options_json = options.model_dump_json()
        job.error_code = ""
        job.started_at = now if status == STATUS_RUNNING else None
        try:
            await db.commit()
        except IntegrityError as exc:
            raise WorldResetError("already_running") from exc
        await db.refresh(job)
        return job


async def _update_job(job_id: str, **values: Any) -> None:
    async with database.AsyncSessionLocal() as db:
        await db.execute(update(WorldResetJob).where(WorldResetJob.id == job_id).values(**values))
        await db.commit()


async def _record(
    server: MinecraftServer, action: str, *, detail: dict[str, Any], message: str = "", success: bool = False
) -> None:
    """
    EN: Write the audit entry and, when a message is given, a notification that ignores the display mode.
    JA: 監査ログを記録する。message がある場合は、表示設定に左右されない通知も作成する。
    """
    async with database.AsyncSessionLocal() as db:
        audit_service.record(
            db, action=action, target=f"server:{server.id}", detail=detail, server_id=server.id
        )
        await db.commit()
        if message:
            await NotificationService.create(
                db,
                type="world_reset",
                title=f"i18n:notifications.world_reset_title?server={_i18n_param(_label(server))}",
                message=message,
                detail=json.dumps({"server_name": _label(server), **detail}, ensure_ascii=False),
                server_id=server.id,
                status="success" if success else "failed",
                progress=100,
            )


async def reserve(
    server: MinecraftServer, options: WorldResetOptions, automation: AutomationRef, *, manual: bool = False
) -> ResetOutcome:
    """
    EN: Reserve a reset for the next launch. Repeated requests refresh the one reservation instead of stacking.
    JA: 次の起動時のリセットを予約する。繰り返し要求しても予約は増えず、1 件の内容を更新する。
    """
    async with database.AsyncSessionLocal() as db:
        if not manual and await _reset_recently(db, server.id):
            return ResetOutcome(ok=True, skipped=True, message="world_reset_too_soon")
    job = await _claim_job(server.id, options, automation, STATUS_PENDING)
    await _record(
        server,
        audit_service.AuditAction.WORLD_RESET_RESERVED,
        detail={"job_id": job.id, "mode": options.mode, "automation": automation.name},
    )
    return ResetOutcome(ok=True, message="world_reset_reserved", detail={"job_id": job.id, "mode": options.mode})


async def _notify_failure(server: MinecraftServer, message: str) -> None:
    async with database.AsyncSessionLocal() as db:
        await NotificationService.create(
            db,
            type="world_reset",
            title=f"i18n:notifications.world_reset_title?server={_i18n_param(_label(server))}",
            message=message,
            detail=json.dumps({"server_name": _label(server)}, ensure_ascii=False),
            server_id=server.id,
            status="failed",
            progress=100,
        )


async def report_missed(server: MinecraftServer, automation: AutomationRef) -> None:
    """
    EN: Tell the user that a timed reset was skipped because SectorTail was not running.
    JA: SectorTail が停止中だったため、定時のリセットを見送ったことを利用者へ知らせる。
    """
    await _notify_failure(
        server, f"i18n:notifications.world_reset_missed?automation={_i18n_param(automation.name)}"
    )


async def report_rejected(server: MinecraftServer, error: WorldResetError) -> None:
    """
    EN: Record a reset that was refused before a job existed, for example because of invalid settings.
    JA: 設定の不備などにより、ジョブの作成前に拒否したリセットを記録する。
    """
    await _record(
        server,
        audit_service.AuditAction.WORLD_RESET_FAILED,
        detail={"error": error.code, "world_intact": error.world_intact},
        message=_reason_message("world_reset_failed", error),
    )


def _reason_message(key: str, error: WorldResetError) -> str:
    return f"i18n:notifications.{key}?reason={_i18n_param(str(error))}"


async def cancel_reservation(db: Any, server: MinecraftServer, actor: Any) -> None:
    """
    EN: Cancel a reservation that has not started. A running reset cannot be cancelled.
    JA: 開始前の予約を取り消す。実行中のリセットは取り消せない。
    """
    result = await db.execute(
        update(WorldResetJob)
        .where(WorldResetJob.server_id == server.id, WorldResetJob.status == STATUS_PENDING)
        .values(status=STATUS_CANCELLED, finished_at=datetime.now(timezone.utc))
    )
    if not result.rowcount:
        running = await get_active_job(db, server.id) is not None
        raise WorldResetError("already_running" if running else "no_reservation")
    audit_service.record(
        db,
        action=audit_service.AuditAction.WORLD_RESET_CANCELLED,
        actor=actor,
        target=f"server:{server.id}",
        server_id=server.id,
    )
    await db.commit()


# ---------------------------------------------------------------------------
# EN: Execution
# JA: 実行
# ---------------------------------------------------------------------------


async def _finish_despite_cancel(work: Awaitable[_T]) -> _T:
    """
    EN: Await work to its end even when the caller is cancelled, then re-raise the cancellation. Files are changed
        in a thread that cannot be stopped, so releasing the locks early would let a launch overlap with it.
    JA: 呼び出し元が中断されても処理を最後まで待ち、その後に中断を伝える。ファイル処理のスレッドは途中で
        止められないため、先にロックを解放すると、処理中のサーバー起動を許してしまう。
    """
    task = asyncio.ensure_future(work)
    cancelled: Optional[asyncio.CancelledError] = None
    while not task.done():
        try:
            await asyncio.shield(task)
        except asyncio.CancelledError as exc:
            if task.cancelled():
                raise
            cancelled = exc
        except Exception:  # noqa: BLE001
            break
    if cancelled is not None:
        if not task.cancelled():
            task.exception()
        raise cancelled
    return task.result()


async def _reset_files(server: MinecraftServer, options: WorldResetOptions, job_id: str) -> engine.ResetResult:
    def work() -> engine.ResetResult:
        engine.recover_interrupted(server.directory)
        return engine.execute_reset(
            build_plan(server, options),
            server_id=server.id,
            job_id=job_id,
            label=f"auto_{options.mode}",
            backup_dir=_backup_dir() if options.backup_enabled else None,
            keep_marker=True,
        )

    try:
        return await asyncio.to_thread(work)
    except WorldResetError as exc:
        if exc.code in _ALREADY_EMPTY:
            return engine.ResetResult(targets=())
        raise
    except Exception as exc:
        logger.error("World reset of server %s failed unexpectedly: %s", server.id, str(exc))
        raise WorldResetError("unexpected", str(exc)) from exc


def _prune_backups(server_id: str, keep: int) -> int:
    """
    EN: Delete older automated backups of a server. Manual reset backups never match the name pattern.
    JA: サーバーの古い自動退避データを削除する。手動リセットの退避データは名前の形式が異なり、対象にならない。
    """
    pattern = re.compile(rf"^{re.escape(server_id)}_auto_(?:terrain|recreate)_(\d{{8}}_\d{{6}})\.zip$")
    folder = Path(_backup_dir())
    if not folder.is_dir():
        return 0
    matches = sorted(
        ((match.group(1), path) for path in folder.iterdir() if (match := pattern.match(path.name))), reverse=True
    )
    removed = 0
    for _stamp, path in matches[keep:]:
        try:
            path.unlink()
            removed += 1
        except OSError as exc:
            logger.warning("Old world reset backup %s could not be removed: %s", path.name, str(exc))
    return removed


async def _complete(
    server: MinecraftServer, options: WorldResetOptions, job_id: str, result: engine.ResetResult, *, notify: bool
) -> str:
    filename = os.path.basename(result.backup_path or "")
    await _update_job(
        job_id,
        status=STATUS_SUCCEEDED,
        finished_at=datetime.now(timezone.utc),
        backup_filename=filename,
        error_code="",
    )
    await asyncio.to_thread(engine.acknowledge, Path(server.directory).resolve(), job_id)
    if options.backup_enabled:
        await asyncio.to_thread(_prune_backups, server.id, options.backup_keep)
    logger.info("World reset of server %s completed (mode=%s, backup=%s)", server.id, options.mode, filename or "-")
    key = "world_reset_done" if filename else "world_reset_done_no_backup" if result.removed else "world_reset_empty"
    await _record(
        server,
        audit_service.AuditAction.WORLD_RESET_COMPLETED,
        detail={"job_id": job_id, "mode": options.mode, "targets": list(result.targets), "backup": filename},
        message=f"i18n:notifications.{key}?backup={_i18n_param(filename)}" if notify else "",
        success=True,
    )
    return filename


async def _fail(server: MinecraftServer, job_id: str, error: WorldResetError, *, status: str, message_key: str) -> None:
    logger.error("World reset of server %s failed: %s %s", server.id, error.code, error.detail)
    finished = None if status == STATUS_PENDING else datetime.now(timezone.utc)
    await _update_job(job_id, status=status, error_code=error.code, finished_at=finished, started_at=None)
    await _record(
        server,
        audit_service.AuditAction.WORLD_RESET_FAILED,
        detail={"job_id": job_id, "error": error.code, "world_intact": error.world_intact},
        message=_reason_message(message_key, error),
    )


# ---------------------------------------------------------------------------
# EN: Launch preparation
# JA: 起動前の処理
# ---------------------------------------------------------------------------


async def _is_restore_incomplete(server_id: str) -> bool:
    """
    EN: Whether a restore is replacing the files right now or was cut short, which leaves old and new files mixed.
    JA: 復元がファイルを置き換えている最中か、途中で止まって新旧のファイルが混ざっているかを返す。
    """
    try:
        async with database.AsyncSessionLocal() as db:
            marker = await db.scalar(
                select(MinecraftServer.incomplete_restore_json).where(MinecraftServer.id == server_id)
            )
    except Exception as exc:  # noqa: BLE001
        logger.debug("Restore state lookup skipped for %s: %s", server_id, str(exc))
        return False
    return bool(marker)


async def prepare_start(process: Any, *, crash_recovery: bool) -> str:
    """
    EN: Run before every process launch, with the world lock held. Returns "" to continue or a START_* reason.
        A restart after a crash never consumes a reservation, so players are not surprised by a sudden reset.
    JA: ワールドロックを保持した状態で、すべてのプロセス起動前に呼び出す。続行する場合は ""、断る場合は START_* を返す。
        クラッシュ後の再起動では予約を消化せず、プレイ中の突然のリセットを防ぐ。
    """
    server_id = process.server_id
    if os.path.isdir(os.path.join(process.server_dir, QUARANTINE_DIR)):
        try:
            await asyncio.to_thread(engine.recover_interrupted, process.server_dir)
        except WorldResetError:
            return START_ROLLBACK_FAILED
    if await _is_restore_incomplete(server_id):
        return START_RESTORE_INCOMPLETE
    if crash_recovery:
        return ""
    try:
        async with database.AsyncSessionLocal() as db:
            job = await get_active_job(db, server_id)
            server = await db.get(MinecraftServer, server_id) if job is not None else None
    except Exception as exc:  # noqa: BLE001
        logger.debug("World reset reservation lookup skipped for %s: %s", server_id, str(exc))
        return ""
    if job is None or server is None or job.status != STATUS_PENDING:
        return ""
    owns_backup_lock = holds_lock(server_id)
    if get_lock(server_id).locked() and not owns_backup_lock:
        return START_BACKUP_RUNNING

    process._stop_requested = False
    process.status = "starting"
    async with nullcontext() if owns_backup_lock else hold_lock(server_id):
        reason = await _finish_despite_cancel(_consume_reservation(server, job))
    if not reason and process._stop_requested:
        return START_CANCELLED
    return reason


async def _consume_reservation(server: MinecraftServer, job: WorldResetJob) -> str:
    async with database.AsyncSessionLocal() as db:
        claimed = await db.execute(
            update(WorldResetJob)
            .where(WorldResetJob.id == job.id, WorldResetJob.status == STATUS_PENDING)
            .values(status=STATUS_RUNNING, started_at=datetime.now(timezone.utc))
        )
        await db.commit()
    if not claimed.rowcount:
        return ""
    options = WorldResetOptions()
    try:
        options = WorldResetOptions.model_validate_json(job.options_json)
        result = await _reset_files(server, options, job.id)
    except (WorldResetError, ValueError) as exc:
        error = exc if isinstance(exc, WorldResetError) else WorldResetError("options_invalid", str(exc))
        if not error.world_intact:
            # EN: Starting with half-moved files could damage the world, whatever the failure setting says.
            # JA: 移動途中のファイルで起動するとワールドが壊れるおそれがあるため、失敗時の設定に関わらず起動しない。
            await _fail(server, job.id, error, status=STATUS_PENDING, message_key="world_reset_rollback_failed")
            return START_ROLLBACK_FAILED
        if options.on_start_failure == ON_FAILURE_START:
            await _fail(server, job.id, error, status=STATUS_FAILED, message_key="world_reset_failed_started")
            return ""
        await _fail(server, job.id, error, status=STATUS_PENDING, message_key="world_reset_failed_blocked")
        return START_RESET_FAILED
    await _complete(server, options, job.id, result, notify=True)
    return ""


# ---------------------------------------------------------------------------
# EN: Scheduled runs
# JA: 定時実行
# ---------------------------------------------------------------------------


async def run_scheduled(
    server: MinecraftServer, options: WorldResetOptions, automation: AutomationRef, *, manual: bool = False
) -> ResetOutcome:
    """
    EN: Announce, stop, back up, reset, and start again if the server was running.
    JA: 予告、停止、退避、リセットを行い、稼働中だった場合は再び起動する。
    """
    async with database.AsyncSessionLocal() as db:
        if not manual and await _reset_recently(db, server.id):
            return ResetOutcome(ok=True, skipped=True, message="world_reset_too_soon")
        active = await get_active_job(db, server.id)
        reserved = None
        if active is not None and active.status == STATUS_PENDING:
            columns = ("automation_id", "automation_name", "timing", "options_json", "created_at")
            reserved = {name: getattr(active, name) for name in columns}
    job = await _claim_job(server.id, options, automation, STATUS_RUNNING)
    try:
        outcome = await _run_claimed(server, options, job.id)
    except asyncio.CancelledError:
        await _restore_reservation(server.id, reserved)
        raise
    if not outcome.ok and outcome.message != "world_reset_restart_failed":
        await _restore_reservation(server.id, reserved)
    return outcome


async def _restore_reservation(server_id: str, reserved: Optional[dict[str, Any]]) -> None:
    """
    EN: Reserve again what an unsuccessful timed run had replaced, so that the planned reset is not lost.
    JA: 定時実行が置き換えた予約を、実行が成功しなかった場合に戻し、予定されていたリセットが失われることを防ぐ。
    """
    if reserved is None:
        return
    async with database.AsyncSessionLocal() as db:
        if await get_active_job(db, server_id) is None:
            db.add(WorldResetJob(id=str(uuid.uuid4()), server_id=server_id, status=STATUS_PENDING, **reserved))
            await db.commit()


async def _run_claimed(server: MinecraftServer, options: WorldResetOptions, job_id: str) -> ResetOutcome:
    from services.minecraft import MinecraftManager

    try:
        # EN: Find setting and disk space problems while the server is still running.
        # JA: 設定や空き容量の問題は、サーバーを止める前に検出する。
        await asyncio.to_thread(build_plan, server, options)
        process = MinecraftManager.get(server.id)
        if process is not None and process.status in ("starting", "stopping"):
            raise WorldResetError("server_busy")
        await _announce(process, options.announce_minutes)
        await _wait_for_backup(server.id)
        # EN: Taken before the backup lock, because a group operation waits for that lock while it has the server.
        # JA: グループ操作はサーバーを確保したままバックアップのロックを待つため、ロックより先に確保する。
        slot = await _reserve_server(server.id)
    except asyncio.CancelledError:
        await _update_job(job_id, status=STATUS_CANCELLED, finished_at=datetime.now(timezone.utc))
        raise
    except WorldResetError as exc:
        if exc.code in _ALREADY_EMPTY:
            await _complete(server, options, job_id, engine.ResetResult(targets=()), notify=False)
            return ResetOutcome(ok=True, skipped=True, message="world_reset_empty")
        await _fail(server, job_id, exc, status=STATUS_FAILED, message_key="world_reset_failed")
        return ResetOutcome(ok=False, message=f"world_reset_{exc.code}")
    with lifecycle_guard.holding(slot):
        return await _finish_despite_cancel(_stop_reset_start(server, options, job_id))


async def _reserve_server(server_id: str) -> lifecycle_guard.LifecycleSlot:
    """
    EN: Wait for a manual or group operation on the server, and give up when it takes too long.
    JA: サーバーに対する手動操作やグループ操作が終わるのを待ち、長くかかる場合はあきらめる。
    """
    deadline = asyncio.get_running_loop().time() + lifecycle_guard.WAIT_SECONDS
    while True:
        try:
            return lifecycle_guard.claim(server_id, lifecycle_guard.RESTARTING)
        except lifecycle_guard.LifecycleBusyError:
            if asyncio.get_running_loop().time() >= deadline:
                raise WorldResetError("server_busy") from None
        await asyncio.sleep(_BACKUP_POLL_SECONDS)


async def _announce(process: Any, minutes: int) -> None:
    if process is None or process.status != "running" or minutes <= 0:
        return
    from services.discord_placeholder_service import _load_app_locale_settings

    _, lang = await _load_app_locale_settings()
    remaining = minutes * 60
    for mark in (remaining, *(value for value in _ANNOUNCE_MARKS if value < remaining), 0):
        while remaining > mark:
            step = min(5, remaining - mark)
            await asyncio.sleep(step)
            remaining -= step
            if process.status != "running":
                return
        if mark == 0:
            return
        if mark >= 60:
            text = translate("world_manager.announce_minutes", lang, minutes=mark // 60)
        else:
            text = translate("world_manager.announce_seconds", lang, seconds=mark)
        await process.send_command(f"say {text}")


async def _wait_for_backup(server_id: str) -> None:
    waited = 0.0
    while get_lock(server_id).locked():
        if waited >= _BACKUP_WAIT_SECONDS:
            raise WorldResetError("backup_running")
        await asyncio.sleep(_BACKUP_POLL_SECONDS)
        waited += _BACKUP_POLL_SECONDS


async def _stop_server(server_id: str) -> bool:
    """
    EN: Stop the server and return whether it was running, or about to restart after a crash.
    JA: サーバーを停止し、稼働中またはクラッシュ後の再起動待ちだったかを返す。
    """
    from services.minecraft import MinecraftManager
    from services.minecraft_control import perform_server_stop

    process = MinecraftManager.get(server_id)
    restart = getattr(process, "_auto_restart_task", None)
    waiting_restart = getattr(process, "status", "") == "crashed" and restart is not None and not restart.done()
    was_active = waiting_restart or getattr(process, "status", "") == "running"
    MinecraftManager.cancel_pending_restart(server_id)
    async with database.AsyncSessionLocal() as db:
        stopped = await perform_server_stop(db, server_id)
    process = MinecraftManager.get(server_id)
    if not stopped.ok or getattr(process, "status", "") in ("running", "starting", "stopping"):
        raise WorldResetError("stop_failed")
    return was_active


async def _stop_reset_start(server: MinecraftServer, options: WorldResetOptions, job_id: str) -> ResetOutcome:
    from services.minecraft_control import perform_server_start

    was_active = False
    failure: Optional[WorldResetError] = None
    detail: dict[str, Any] = {"job_id": job_id, "mode": options.mode}
    try:
        async with hold_lock(server.id):
            was_active = await _stop_server(server.id)
            lock = world_lock(server.id)
            if lock.locked():
                raise WorldResetError("server_busy")
            async with lock:
                result = await _reset_files(server, options, job_id)
                detail["backup"] = await _complete(server, options, job_id, result, notify=False)
    except WorldResetError as exc:
        failure = exc
        key = "world_reset_failed" if exc.world_intact else "world_reset_rollback_failed"
        await _fail(server, job_id, exc, status=STATUS_FAILED, message_key=key)

    if was_active and (failure is None or failure.world_intact):
        async with database.AsyncSessionLocal() as db:
            started = await perform_server_start(db, server.id, unattended=True)
        detail["restarted"] = started.ok
        if failure is None and not started.ok:
            return ResetOutcome(ok=False, message="world_reset_restart_failed", detail=detail)
    if failure is not None:
        return ResetOutcome(ok=False, message=f"world_reset_{failure.code}", detail=detail)
    return ResetOutcome(ok=True, message="world_reset_done", detail=detail)


# ---------------------------------------------------------------------------
# EN: Recovery
# JA: 復旧
# ---------------------------------------------------------------------------


async def recover_on_boot() -> int:
    """
    EN: Undo or finish resets interrupted by a crash of SectorTail before any server is started.
    JA: SectorTail の異常終了で中断したリセットを、どのサーバーも起動しないうちに取り消すか完了させる。
    """
    async with database.AsyncSessionLocal() as db:
        servers = list((await db.execute(select(MinecraftServer))).scalars().all())
        running = {
            job.server_id: job
            for job in (
                await db.execute(select(WorldResetJob).where(WorldResetJob.status == STATUS_RUNNING))
            ).scalars()
        }
    handled = 0
    for server in servers:
        job = running.get(server.id)
        if job is None and not os.path.isdir(os.path.join(server.directory or "", QUARANTINE_DIR)):
            continue
        handled += 1
        completed: dict[str, bool] = {}
        try:
            completed = await asyncio.to_thread(engine.recover_interrupted, server.directory)
            error = WorldResetError("interrupted")
        except WorldResetError as exc:
            error = exc
        if job is None:
            continue
        if completed.get(job.id):
            await _update_job(job.id, status=STATUS_SUCCEEDED, finished_at=datetime.now(timezone.utc), error_code="")
            continue
        keep_reservation = job.timing == TIMING_NEXT_START
        key = "world_reset_rollback_failed" if not error.world_intact else "world_reset_interrupted"
        await _fail(
            server, job.id, error, status=STATUS_PENDING if keep_reservation else STATUS_FAILED, message_key=key
        )
    return handled
