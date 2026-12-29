# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Starts, stops, and restarts the servers of a group one at a time. The work belongs to SectorTail, not to the browser
    that asked for it. Starting goes from the first server to the last and waits until each one accepts connections;
    stopping goes the other way round.
JA: グループのサーバーを 1 台ずつ起動・停止・再起動する。処理は依頼元のブラウザーではなく SectorTail 本体で続く。
    起動は先頭から順に、接続を受け付けるまで待ちながら進め、停止は逆の順に進める。
"""

from __future__ import annotations

import asyncio
import time
import uuid
from collections.abc import Collection, Sequence
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Optional

import database
from core.i18n_helper import _i18n_param
from core.logging import get_logger
from models import MinecraftServer, Notification, ServerGroup, User
from sqlalchemy import update

from services import alert_events, audit_service, crash_guard_service, lifecycle_guard
from services.backup_state import get_lock
from services.minecraft import MinecraftManager
from services.notification_service import NotificationService
from services.server_capabilities import get_server_capabilities
from services.server_properties import read_raw_properties
from services.server_protocol_ping import probe_server_protocol
from services.world_reset.service import world_lock

logger = get_logger("app.server_groups")

START = "start"
STOP = "stop"
RESTART = "restart"

RUNNING = "running"
SUCCEEDED = "success"
FAILED = "failed"
CANCELLED = "cancelled"

# EN: States of one server within an operation.
# JA: 操作の中での、1 台のサーバーの状態。
PENDING = "pending"
BUSY = "busy"
STOPPING = "stopping"
STOPPED = "stopped"
STARTING = "starting"
PREPARING = "preparing"
DONE = "done"
SKIPPED = "skipped"
ERROR = "failed"
NOT_RUN = "not_run"

NOTIFICATION_TYPE = "server_group"
_TITLES = {
    START: "i18n:notifications.server_group_start",
    STOP: "i18n:notifications.server_group_stop",
    RESTART: "i18n:notifications.server_group_restart",
}
# EN: States worth telling about while the operation runs. The others follow from the next one or from the result.
# JA: 実行中に知らせる状態。ほかの状態は、次の知らせか結果から分かる。
_STEP_MESSAGES = {
    BUSY: "i18n:notifications.server_group_step_busy",
    STOPPING: "i18n:notifications.server_group_step_stopping",
    STARTING: "i18n:notifications.server_group_step_starting",
    PREPARING: "i18n:notifications.server_group_step_preparing",
}
# EN: Reasons that have their own text in server_groups.reason.
# JA: server_groups.reason に専用の文がある理由。
_TOLD_REASONS = frozenset(
    {
        "busy",
        "not_ready",
        "crashed",
        "stopped_early",
        "force_stopped",
        "port_in_use",
        "port_active_conflict",
        "launch_file_not_found",
        "crash_guard_open",
    }
)
_POLL_SECONDS = 1.0
# EN: Servers that do not listen for players count as ready once they have kept running this long.
# JA: 接続を待ち受けない種別は、この時間動き続ければ準備完了とみなす。
_SETTLE_SECONDS = 5.0
_CANCEL_ALL_SECONDS = 120.0
# EN: How long something may keep using the ports of a stopped server. A large server that had to be killed ends late.
# JA: 停止したサーバーのポートを何かが使い続けているときに待つ時間の上限。強制終了が必要だった大きなサーバーは、
#     終わるのが遅いため。
_PORT_WAIT_SECONDS = 30.0


class GroupRunError(Exception):
    """
    EN: The operation cannot begin. `code` names an entry of api.server_groups.
    JA: 操作を始められないことを表す。`code` は api.server_groups の項目名。
    """

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


@dataclass
class GroupRunServer:
    id: str
    name: str
    server_type: str = ""
    port: int = 0
    directory: str = ""
    state: str = PENDING
    reason: str = ""


@dataclass(eq=False)
class GroupRun:
    group_id: str
    group_name: str
    action: str
    servers: list[GroupRunServer]
    # EN: Every server of the group. Only people who can see all of them are told about the progress.
    # JA: グループの全サーバー。すべてを見られる人だけに進み具合を知らせるために使う。
    member_ids: list[str]
    ready_timeout_seconds: int
    actor_id: Optional[str] = None
    unattended: bool = False
    # EN: Identifies the automation step that began the operation, so a retry of that step can continue it.
    # JA: 操作を始めたオートメーションのアクションを表す。同じアクションの再試行で、続きから進めるために使う。
    origin: str = ""
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    status: str = RUNNING
    started_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    finished_at: Optional[datetime] = None
    cancel_requested: bool = False
    notification_id: str = ""
    hold: Optional[lifecycle_guard.GroupHold] = None
    task: Optional[asyncio.Task[None]] = None

    @property
    def killed(self) -> set[str]:
        return self.hold.killed if self.hold is not None else set()

    @property
    def interrupted(self) -> bool:
        return self.cancel_requested or bool(self.killed)

    @property
    def unfinished_ids(self) -> list[str]:
        """
        EN: Servers that "continue" would start. Empty while running and for a stop, which simply can be repeated.
        JA: 「続きから」で起動するサーバー。実行中と、もう一度行えばよい停止では空になる。
        """
        if self.status not in (FAILED, CANCELLED) or self.action == STOP:
            return []
        return [server.id for server in self.servers if server.state not in (DONE, SKIPPED)]


# EN: The latest operation of each group. The result stays until the next one, so the list can explain what happened.
# JA: グループごとの最新の操作。何が起きたかを一覧で示せるよう、次の操作まで結果を残す。
_runs: dict[str, GroupRun] = {}


def latest_run(group_id: str) -> Optional[GroupRun]:
    return _runs.get(group_id)


def is_running(group_id: str) -> bool:
    run = _runs.get(group_id)
    return run is not None and run.status == RUNNING


def forget(group_id: str) -> None:
    if not is_running(group_id):
        _runs.pop(group_id, None)


def describe_run(run: GroupRun, visible_ids: Collection[str]) -> dict[str, Any]:
    """
    EN: The operation as far as the user may see it.
    JA: 利用者が見てよい範囲の、操作の状況。
    """
    return {
        "id": run.id,
        "action": run.action,
        "status": run.status,
        "cancelling": run.status == RUNNING and run.cancel_requested,
        "can_resume": bool(run.unfinished_ids),
        "started_at": run.started_at,
        "finished_at": run.finished_at,
        "servers": [
            {"id": server.id, "state": server.state, "reason": server.reason}
            for server in run.servers
            if server.id in visible_ids
        ],
    }


def _status(server_id: str) -> str:
    return str(getattr(MinecraftManager.get(server_id), "status", "") or "stopped")


def _restart_pending(server_id: str) -> bool:
    process = MinecraftManager.get(server_id)
    restart = getattr(process, "_auto_restart_task", None)
    return getattr(process, "status", "") == "crashed" and restart is not None and not restart.done()


def _is_active(server_id: str) -> bool:
    return _status(server_id) in ("running", "starting") or _restart_pending(server_id)


def begin(
    group: ServerGroup,
    members: Sequence[MinecraftServer],
    action: str,
    *,
    targets: Sequence[MinecraftServer],
    actor: Optional[User] = None,
    unattended: bool = False,
    origin: str = "",
) -> GroupRun:
    """
    EN: Begin an operation in the background. `targets` are the members the user may control, in starting order.
    JA: 操作をバックグラウンドで始める。`targets` は、利用者が操作できるメンバーを起動順に並べたもの。
    """
    if is_running(group.id):
        raise GroupRunError("already_running")
    if action == RESTART:
        targets = [server for server in targets if _is_active(server.id)]
    if action == START:
        needed = any(_status(server.id) != "running" for server in targets)
    else:
        needed = any(_is_active(server.id) for server in targets)
    if not needed:
        raise GroupRunError("nothing_to_start" if action == START else "nothing_to_stop")
    run = GroupRun(
        group_id=group.id,
        group_name=group.name,
        action=action,
        servers=[
            GroupRunServer(
                server.id,
                server.display_name or server.name,
                server_type=server.server_type or "",
                port=server.port or 0,
                directory=server.directory or "",
            )
            for server in targets
        ],
        member_ids=[server.id for server in members],
        ready_timeout_seconds=group.ready_timeout_seconds,
        actor_id=actor.id if actor else None,
        unattended=unattended,
        origin=origin,
    )
    _runs[group.id] = run
    run.task = asyncio.create_task(_execute(run))
    return run


async def wait_for(run: GroupRun) -> None:
    """
    EN: Wait for the end of an operation. Giving up on the wait does not touch the operation itself.
    JA: 操作が終わるまで待つ。待つのをやめても、操作そのものは続く。
    """
    if run.task is not None:
        await asyncio.wait({run.task})


def cancel_run(run: GroupRun) -> None:
    """
    EN: Stop before the next server. The server being worked on is left in a clean state first.
    JA: 次のサーバーへ進む前に中止する。処理中のサーバーは、起動または停止を終えてから終わる。
    """
    run.cancel_requested = True
    if run.hold is not None:
        run.hold.cancelled = True


async def cancel_all() -> None:
    """
    EN: Cancel every operation and wait until the servers being worked on are done.
    JA: すべての操作を中止し、処理中のサーバーが終わるまで待つ。
    """
    active = [run for run in _runs.values() if run.status == RUNNING]
    for run in active:
        cancel_run(run)
    tasks = [run.task for run in active if run.task is not None]
    if tasks:
        await asyncio.wait(tasks, timeout=_CANCEL_ALL_SECONDS)


async def shutdown() -> None:
    """
    EN: Drop running operations at once; the servers themselves are stopped by the caller.
    JA: 実行中の操作をただちに打ち切る。サーバー本体の停止は呼び出し元が行う。
    """
    tasks = [run.task for run in _runs.values() if run.task is not None and not run.task.done()]
    for task in tasks:
        task.cancel()
    if tasks:
        await asyncio.wait(tasks, timeout=5.0)


async def close_interrupted_notifications() -> None:
    """
    EN: Mark operations as failed that were cut off when SectorTail stopped.
    JA: SectorTail の停止で途切れた操作の通知を、失敗として閉じる。
    """
    async with database.AsyncSessionLocal() as db:
        await db.execute(
            update(Notification)
            .where(Notification.type == NOTIFICATION_TYPE, Notification.status == RUNNING)
            .values(
                status=FAILED,
                message="i18n:notifications.server_group_interrupted",
                completed_at=datetime.now(timezone.utc),
            )
        )
        await db.commit()


# ---------------------------------------------------------------------------
# EN: Execution
# JA: 実行
# ---------------------------------------------------------------------------


async def _execute(run: GroupRun) -> None:
    try:
        with lifecycle_guard.hold_group(server.id for server in run.servers) as hold:
            run.hold = hold
            hold.cancelled = run.cancel_requested
            await _announce_begin(run)
            if run.action in (STOP, RESTART):
                await _stop_servers(run)
            if run.action in (START, RESTART):
                await _start_servers(run)
        _settle(run)
    except asyncio.CancelledError:
        run.status = CANCELLED
        run.finished_at = datetime.now(timezone.utc)
        raise
    except Exception as exc:  # noqa: BLE001
        logger.error("Group operation %s of '%s' failed: %s", run.action, run.group_name, str(exc))
        run.status = FAILED
    run.finished_at = datetime.now(timezone.utc)
    try:
        await _announce_end(run)
    except Exception as exc:  # noqa: BLE001
        logger.warning("Result of a group operation could not be announced: %s", str(exc))


def _settle(run: GroupRun) -> None:
    """
    EN: Name the overall result once every server has had its turn.
    JA: 全サーバーの処理が終わったあと、全体の結果を決める。
    """
    for server in run.servers:
        if server.state in (PENDING, STOPPED):
            server.state = NOT_RUN
    if any(server.state == ERROR for server in run.servers) or run.killed:
        run.status = FAILED
    elif run.cancel_requested and any(server.state == NOT_RUN for server in run.servers):
        run.status = CANCELLED
    else:
        run.status = SUCCEEDED


async def _stop_servers(run: GroupRun) -> None:
    for server in reversed(run.servers):
        if run.interrupted:
            return
        await _step(run, server, _stop_one)


async def _start_servers(run: GroupRun) -> None:
    for server in run.servers:
        # EN: A server that could not be stopped for a restart keeps running, and the ones after it still start.
        # JA: 再起動のために停止できなかったサーバーは動いたままとし、それより後ろの起動は続ける。
        if server.state == ERROR:
            continue
        if run.interrupted:
            return
        await _step(run, server, _start_one)
        if server.state == ERROR:
            return


async def _step(run: GroupRun, server: GroupRunServer, work: Any) -> None:
    try:
        await work(run, server)
    except lifecycle_guard.LifecycleBusyError:
        await _set_state(run, server, ERROR, "busy")
    except Exception as exc:  # noqa: BLE001
        logger.error("Group operation %s failed for server %s: %s", run.action, server.id, str(exc))
        await _set_state(run, server, ERROR, "unexpected")


async def _set_state(run: GroupRun, server: GroupRunServer, state: str, reason: str = "") -> None:
    server.state, server.reason = state, reason
    if state == ERROR:
        logger.warning("Group operation %s of '%s' failed for server %s: %s", run.action, run.group_name, server.id, reason)
    await _announce_progress(run, server)


async def _wait_until_free(run: GroupRun, server: GroupRunServer) -> bool:
    """
    EN: Wait for a backup or world reset of the server to end. False when the operation was cancelled meanwhile.
    JA: サーバーのバックアップやワールドのリセットが終わるのを待つ。その間に中止された場合は False を返す。
    """
    deadline = time.monotonic() + lifecycle_guard.WAIT_SECONDS
    while get_lock(server.id).locked() or world_lock(server.id).locked():
        if run.interrupted:
            return False
        if time.monotonic() >= deadline:
            raise lifecycle_guard.LifecycleBusyError("backup")
        if server.state != BUSY:
            await _set_state(run, server, BUSY)
        await asyncio.sleep(_POLL_SECONDS)
    return not run.interrupted


async def _stop_one(run: GroupRun, server: GroupRunServer) -> None:
    from services.minecraft_control import perform_server_stop

    if not _is_active(server.id):
        await _set_state(run, server, SKIPPED)
        return
    if not await _wait_until_free(run, server):
        server.state = PENDING
        return
    async with lifecycle_guard.reserve(server.id, lifecycle_guard.STOPPING, wait_seconds=lifecycle_guard.WAIT_SECONDS):
        await _set_state(run, server, STOPPING)
        MinecraftManager.cancel_pending_restart(server.id)
        async with database.AsyncSessionLocal() as db:
            result = await perform_server_stop(db, server.id)
            if not result.ok or _status(server.id) in ("running", "starting", "stopping"):
                await _set_state(run, server, ERROR, result.message if not result.ok else "stop_failed")
                return
            await _record(run, server, audit_service.AuditAction.SERVER_STOP, alert_events.EVT_SERVER_STOP)
    await _set_state(run, server, STOPPED if run.action == RESTART else DONE)


async def _start_one(run: GroupRun, server: GroupRunServer) -> None:
    from services.minecraft_control import RESULT_CANCELLED, perform_server_start

    started_here = False
    if _status(server.id) != "running":
        if not await _wait_until_free(run, server):
            server.state = PENDING
            return
        async with lifecycle_guard.reserve(
            server.id, lifecycle_guard.STARTING, wait_seconds=lifecycle_guard.WAIT_SECONDS
        ):
            await _set_state(run, server, STARTING)
            async with database.AsyncSessionLocal() as db:
                result = await perform_server_start(
                    db, server.id, unattended=run.unattended, port_wait_seconds=_PORT_WAIT_SECONDS if run.action == RESTART else 0.0
                )
                if result.message == RESULT_CANCELLED:
                    server.state = PENDING
                    return
                if not result.ok or result.message == crash_guard_service.RESULT_BLOCKED:
                    await _set_state(run, server, ERROR, result.message)
                    return
                started_here = not result.skipped
                if started_here:
                    await _record(run, server, audit_service.AuditAction.SERVER_START, alert_events.EVT_SERVER_START)
    # EN: A server that was already up may still be loading, so it gets the rest of its time. One that has been up for
    #     longer than the limit is passed over, which lets "continue" move past a server that never answers.
    # JA: すでに動いているサーバーも読み込み中の場合があるため、残り時間の分だけ待つ。上限より長く動いている場合は
    #     待たない。応答しないサーバーがあっても、「続きから」で次へ進める。
    remaining = run.ready_timeout_seconds - (0.0 if started_here else _uptime(server.id))
    reason = ""
    if remaining > 0:
        await _set_state(run, server, PREPARING)
        reason = await _wait_until_ready(run, server, remaining)
    if reason:
        await _set_state(run, server, ERROR, reason)
    else:
        await _set_state(run, server, DONE if started_here else SKIPPED)


def _uptime(server_id: str) -> float:
    started_at = getattr(MinecraftManager.get(server_id), "started_at", None)
    if started_at is None:
        return 0.0
    return (datetime.now(timezone.utc) - started_at).total_seconds()


async def _wait_until_ready(run: GroupRun, server: GroupRunServer, timeout: float) -> str:
    """
    EN: Wait until the server accepts connections and return why it did not, or an empty string.
    JA: サーバーが接続を受け付けるまで待ち、受け付けなかった場合はその理由を、受け付けた場合は空文字を返す。
    """
    deadline = time.monotonic() + timeout
    while True:
        if server.id in run.killed:
            return "force_stopped"
        status = _status(server.id)
        if status == "running":
            if await _answers(server):
                return ""
        elif status == "crashed" and not _restart_pending(server.id):
            return "crashed"
        elif status == "stopped":
            return "stopped_early"
        # EN: Cancelling keeps the server that has just been started; it finishes loading on its own.
        # JA: 中止しても、起動したばかりのサーバーはそのまま残す。読み込みは自身で続ける。
        if run.cancel_requested:
            return ""
        if time.monotonic() >= deadline:
            return "not_ready"
        await asyncio.sleep(_POLL_SECONDS)


async def _answers(server: GroupRunServer) -> bool:
    capabilities = get_server_capabilities(server.server_type)
    if not capabilities.is_listening or capabilities.ping_protocol == "none":
        return _uptime(server.id) >= _SETTLE_SECONDS
    properties = await asyncio.to_thread(read_raw_properties, server.directory)
    host = properties.get("server-ip", "").strip() or "127.0.0.1"
    if capabilities.ping_protocol == "java_slp" and properties.get("enable-status", "").strip().lower() == "false":
        return await _accepts_tcp(host, server.port)
    if await probe_server_protocol(server.server_type, server.port, host=host, timeout=2.0) is not None:
        return True
    # EN: Bedrock can be set up to take connections over TCP. It then has no UDP port that would answer the question.
    # JA: Bedrock は TCP で接続を受け付ける構成にもできる。その場合、問い合わせに答える UDP のポートがない。
    return server.server_type == "bedrock" and await _accepts_tcp(host, server.port)


async def _accepts_tcp(host: str, port: int) -> bool:
    """
    EN: Readiness of a server that leaves status requests unanswered.
    JA: 状態の問い合わせに答えないサーバーが、接続を受け付けるかを調べる。
    """
    try:
        _, writer = await asyncio.wait_for(asyncio.open_connection(host, port), timeout=2.0)
    except (OSError, asyncio.TimeoutError):
        return False
    writer.close()
    return True


# ---------------------------------------------------------------------------
# EN: Records and notifications
# JA: 記録と通知
# ---------------------------------------------------------------------------


# EN: Records and notifications only describe the operation. When the database is busy for too long they are given up, and
#     the servers are handled as planned.
# JA: 記録と通知は操作の説明にすぎない。データベースが長く混んでいるときは記録や通知をあきらめ、サーバーの操作は
#     予定どおり続ける。
async def _record(run: GroupRun, server: GroupRunServer, action: str, event: str) -> None:
    try:
        async with database.AsyncSessionLocal() as db:
            actor = await db.get(User, run.actor_id) if run.actor_id else None
            audit_service.record(
                db, action, actor=actor, target=server.name, detail={"server_group": run.group_name}, server_id=server.id
            )
            await db.commit()
        await alert_events.emit_event(event, server_id=server.id, label=server.name)
    except Exception as exc:  # noqa: BLE001
        logger.warning("Audit entry %s of server %s could not be stored: %s", action, server.id, str(exc))


async def _announce_begin(run: GroupRun) -> None:
    try:
        async with database.AsyncSessionLocal() as db:
            notification = await NotificationService.create(
                db,
                type=NOTIFICATION_TYPE,
                title=f"{_TITLES[run.action]}?group={_i18n_param(run.group_name)}",
                member_ids=run.member_ids,
            )
            run.notification_id = notification.id
    except Exception as exc:  # noqa: BLE001
        logger.warning("Group operation could not be announced: %s", str(exc))


async def _announce_progress(run: GroupRun, server: GroupRunServer) -> None:
    finished = sum(item.state in (DONE, SKIPPED, ERROR) for item in run.servers)
    if run.action == RESTART:
        # EN: Each server is stopped and started again, so a stopped one is half done.
        # JA: 各サーバーを停止してから起動するため、停止まで済んだサーバーは半分終わったとみなす。
        finished += 0.5 * sum(item.state in (STOPPED, STARTING, PREPARING) for item in run.servers)
    if not run.notification_id or server.state not in _STEP_MESSAGES:
        return
    try:
        await NotificationService.update(
            None,
            run.notification_id,
            progress=int(100 * finished / len(run.servers)),
            message=f"{_STEP_MESSAGES[server.state]}?server={_i18n_param(server.name)}",
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("Progress of a group operation could not be announced: %s", str(exc))


async def _announce_end(run: GroupRun) -> None:
    if not run.notification_id:
        return
    failed = [server for server in run.servers if server.state == ERROR]
    if run.status == SUCCEEDED:
        message = "i18n:notifications.server_group_done"
    elif run.status == CANCELLED:
        message = "i18n:notifications.server_group_cancelled"
    elif failed:
        names = ", ".join(server.name for server in failed)
        reason = failed[0].reason if failed[0].reason in _TOLD_REASONS else "unexpected"
        message = (
            f"i18n:notifications.server_group_failed_because?servers={_i18n_param(names)}"
            f"&reason={_i18n_param(f'i18n:server_groups.reason.{reason}')}"
        )
    else:
        message = "i18n:notifications.server_group_stopped_by_force"
    await NotificationService.update(None, run.notification_id, status=run.status, progress=100, message=message)
