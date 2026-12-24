# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Task handler registry and server lifecycle task execution dispatchers.
JA: タスク実行ハンドラの中央レジストリおよびサーバーライフサイクルタスクのディスパッチャ。
"""

from __future__ import annotations

import asyncio
import logging
import shlex
from dataclasses import dataclass, field
from functools import partial
from typing import Any, Awaitable, Callable, Optional

from core.i18n_helper import _i18n_param

logger = logging.getLogger(__name__)


@dataclass
class TaskExecContext:
    db: Any
    profile: Any
    notif_id: str
    task: dict[str, Any]
    default_server: Optional[str] = None
    run_mode: str = "normal"  # "normal" | "manual" | "test_safe"
    trigger_meta: dict[str, Any] = field(default_factory=dict)
    shared_vars: dict[str, Any] = field(default_factory=dict)

    @property
    def task_type(self) -> str:
        return self.task.get("task_type") or ""

    @property
    def params(self) -> dict[str, Any]:
        return self.task.get("params") or {}

    @property
    def server_id(self) -> Optional[str]:
        # EN: Pin target execution to profile.server_id when profile is scoped to an individual server.
        # JA: サーバー単位プロファイルでは別サーバーへの越境実行を防ぐため profile.server_id を優先固定する。
        profile_sid = getattr(self.profile, "server_id", None)
        if profile_sid:
            return str(profile_sid)
        return self.task.get("server_id") or self.params.get("server_id") or self.default_server


@dataclass
class TaskExecResult:
    ok: bool
    message: str = ""
    detail: dict[str, Any] = field(default_factory=dict)
    skipped: bool = False


TaskHandler = Callable[[TaskExecContext], Awaitable[TaskExecResult]]


_REGISTRY: dict[str, TaskHandler] = {}


def register(task_type: str) -> Callable[[TaskHandler], TaskHandler]:
    def deco(fn: TaskHandler) -> TaskHandler:
        _REGISTRY[task_type] = fn
        return fn

    return deco


def get_handler(task_type: str) -> Optional[TaskHandler]:
    return _REGISTRY.get(task_type)


async def run_task(ctx: TaskExecContext) -> TaskExecResult:
    handler = get_handler(ctx.task_type)
    if handler is None:
        logger.info("Task handler not registered yet: %s (no-op)", ctx.task_type)
        return TaskExecResult(ok=True, skipped=True, message=f"no-op:{ctx.task_type}")
    # EN: Skip destructive actions and in-app notification writes when executing under test_safe dry-run mode.
    # JA: 安全テストモード (test_safe) では破壊的操作および通知レコード書き込みを含めた副作用をスキップする。
    if ctx.run_mode == "test_safe" and ctx.task_type != "wait":
        return TaskExecResult(
            ok=True,
            skipped=True,
            message=f"test_safe_dry_run:{ctx.task_type}",
            detail={"run_mode": ctx.run_mode, "dry_run": True, "server_id": ctx.server_id},
        )
    timeout = int(ctx.task.get("timeout_seconds") or 0)
    if timeout > 0:
        try:
            return await asyncio.wait_for(handler(ctx), timeout=timeout)
        except asyncio.TimeoutError:
            return TaskExecResult(ok=False, message=f"timeout:{timeout}s")
    return await handler(ctx)


# ---------------------------------------------------------------------------
# EN: Core server lifecycle task handlers.
# JA: サーバーライフサイクル制御タスクハンドラ。
# ---------------------------------------------------------------------------
#
#  サーバー制御は共通の高水準 API services.minecraft_control に集約し、
#  ハンドラからは perform_server_xxx() を呼ぶ。これにより:
#    - 起動前に DB から ServerType に応じた MinecraftProcess を組み立て、
#      MinecraftManager に登録する処理が常に実行される (= 起動が止まらない)。
#    - 停止 / 強制停止は「もう止まっている」を no-op success として扱う。
#    - DB の MinecraftServer.status を成功時に同期する。
#    - 履歴に server_id / server_name を埋め込み、成功 / 失敗 / no-op を
#      区別できるようにする。
def _get_proc(server_id: Optional[str]):
    """
    EN: Retrieve running Minecraft process instance without creating a new instance.
    JA: 新規プロセスを起動せずに既存の稼働中Minecraftプロセスインスタンスを取得する。
    """
    from services.minecraft import MinecraftManager

    if not server_id:
        return None
    return MinecraftManager.get(server_id)


def _to_task_result(res) -> TaskExecResult:
    """
    EN: Convert ServerControlResult into standardized TaskExecResult.
    JA: ServerControlResultを標準のTaskExecResult実行結果構造へ変換する。
    """
    return TaskExecResult(
        ok=bool(res.ok),
        skipped=bool(res.skipped),
        message=res.message or "",
        detail=dict(res.detail or {}),
    )


async def _run_lifecycle(ctx: TaskExecContext, operation: str, workflow: Callable[[Any, str], Awaitable[Any]]) -> TaskExecResult:
    """
    EN: Wait for a manual or group operation on the server to finish, and skip the task when that takes too long.
    JA: サーバーに対する手動操作やグループ操作が終わるのを待ち、時間内に空かない場合はタスクを見送る。
    """
    from services import lifecycle_guard

    if not ctx.server_id:
        return TaskExecResult(ok=False, message="server_id_required")
    try:
        async with lifecycle_guard.reserve(ctx.server_id, operation, wait_seconds=lifecycle_guard.WAIT_SECONDS):
            return _to_task_result(await workflow(ctx.db, ctx.server_id))
    except lifecycle_guard.LifecycleBusyError:
        return TaskExecResult(
            ok=True, skipped=True, message=lifecycle_guard.RESULT_BUSY, detail={"server_id": ctx.server_id}
        )


@register("server_start")
async def _h_server_start(ctx: TaskExecContext) -> TaskExecResult:
    from services.minecraft_control import perform_server_start

    return await _run_lifecycle(ctx, "starting", partial(perform_server_start, unattended=True))


@register("server_stop")
async def _h_server_stop(ctx: TaskExecContext) -> TaskExecResult:
    from services.minecraft_control import perform_server_stop

    return await _run_lifecycle(ctx, "stopping", perform_server_stop)


@register("server_restart")
async def _h_server_restart(ctx: TaskExecContext) -> TaskExecResult:
    from services.minecraft_control import perform_server_restart

    return await _run_lifecycle(ctx, "restarting", partial(perform_server_restart, unattended=True))


@register("server_force_stop")
async def _h_server_force_stop(ctx: TaskExecContext) -> TaskExecResult:
    from services.minecraft_control import perform_server_force_stop

    if not ctx.server_id:
        return TaskExecResult(ok=False, message="server_id_required")
    return _to_task_result(await perform_server_force_stop(ctx.db, ctx.server_id))


@register("server_force_restart")
async def _h_server_force_restart(ctx: TaskExecContext) -> TaskExecResult:
    from services.minecraft_control import perform_server_force_restart

    return await _run_lifecycle(ctx, "restarting", partial(perform_server_force_restart, unattended=True))


async def _run_group(ctx: TaskExecContext, action: str) -> TaskExecResult:
    """
    EN: Start, stop, or restart the whole server group and wait for the result. A retry of the same step carries on with
        the servers that are left, because repeating a restart would skip the ones that failed to come back.
    JA: サーバーグループ全体を起動・停止・再起動し、結果を待つ。同じアクションの再試行では、残ったサーバーから続ける。
        再起動をやり直すと、起動できなかったサーバーが「動いていない」とみなされて対象から外れるため。
    """
    from models import ServerGroup

    from services import server_group_runner as runner
    from services.server_group_service import group_members

    group_id = getattr(ctx.profile, "group_id", None)
    group = await ctx.db.get(ServerGroup, group_id) if group_id else None
    if group is None:
        return TaskExecResult(ok=False, message="group_not_found")
    members = (await group_members(ctx.db, [group.id]))[group.id]
    origin = f"{ctx.profile.id}:{ctx.notif_id}:{id(ctx.task)}"
    previous = runner.latest_run(group.id)
    targets = members
    if previous is not None and previous.origin == origin and previous.unfinished_ids:
        unfinished = set(previous.unfinished_ids)
        action, targets = runner.START, [server for server in members if server.id in unfinished]
    detail: dict[str, Any] = {"group_id": group.id, "group_name": group.name}
    try:
        run = runner.begin(group, members, action, targets=targets, unattended=True, origin=origin)
    except runner.GroupRunError as refused:
        return TaskExecResult(ok=True, skipped=True, message=f"group_{refused.code}", detail=detail)
    try:
        await runner.wait_for(run)
    except asyncio.CancelledError:
        runner.cancel_run(run)
        raise
    detail["servers"] = [
        {"server_name": server.name, "state": server.state, "reason": server.reason} for server in run.servers
    ]
    messages = {runner.SUCCEEDED: f"group_{action}_done", runner.CANCELLED: "group_cancelled"}
    return TaskExecResult(
        ok=run.status == runner.SUCCEEDED, message=messages.get(run.status, f"group_{action}_failed"), detail=detail
    )


@register("group_start")
async def _h_group_start(ctx: TaskExecContext) -> TaskExecResult:
    return await _run_group(ctx, "start")


@register("group_stop")
async def _h_group_stop(ctx: TaskExecContext) -> TaskExecResult:
    return await _run_group(ctx, "stop")


@register("group_restart")
async def _h_group_restart(ctx: TaskExecContext) -> TaskExecResult:
    return await _run_group(ctx, "restart")


@register("command")
async def _h_command(ctx: TaskExecContext) -> TaskExecResult:
    proc = _get_proc(ctx.server_id)
    if not proc:
        return TaskExecResult(ok=False, message="server_not_found")
    if proc.status != "running":
        return TaskExecResult(ok=True, skipped=True, message="server_not_running")
    cmd = str(ctx.params.get("command") or "").strip()
    if not cmd:
        return TaskExecResult(ok=False, message="empty_command")
    ok = await proc.send_command(cmd)
    return TaskExecResult(ok=bool(ok), message="sent" if ok else "send_failed", detail={"command": cmd})


@register("backup_run_profile")
async def _h_backup_run_profile(ctx: TaskExecContext) -> TaskExecResult:
    from models import BackupProfile, MinecraftServer
    from sqlalchemy import select

    from services import backup_service
    from services.notification_service import NotificationService

    profile_id = str(ctx.params.get("profile_id") or "").strip()
    if not profile_id:
        return TaskExecResult(ok=False, message="profile_id_required")
    if not ctx.server_id:
        return TaskExecResult(ok=False, message="server_id_required")

    p_res = await ctx.db.execute(select(BackupProfile).where(BackupProfile.id == profile_id))
    b_prof = p_res.scalar_one_or_none()
    s_res = await ctx.db.execute(select(MinecraftServer).where(MinecraftServer.id == ctx.server_id))
    srv = s_res.scalar_one_or_none()
    if not b_prof or not srv:
        return TaskExecResult(ok=False, message="backup_profile_or_server_not_found")
    if b_prof.server_id and b_prof.server_id != ctx.server_id:
        return TaskExecResult(ok=False, message="backup_profile_server_mismatch")

    # ハードコード英語 ("Backup: ...") を i18n キー形式へ変更。
    notif = await NotificationService.create(
        ctx.db,
        type="backup",
        title=f"i18n:backup.notif_title?profile={_i18n_param(b_prof.name)}",
        message="i18n:backup.notif.starting",
        server_id=ctx.server_id,
        visibility=ctx.profile.notification_center_mode,
    )
    try:
        ok = await backup_service.execute_profile_backup(ctx.db, b_prof, srv, notif.id)
    except asyncio.CancelledError:
        await NotificationService.update(None, notif.id, status="cancelled", message="i18n:automation.notif_cancelled")
        raise
    detail_out: dict[str, Any] = {"profile_id": profile_id, "notif_id": notif.id}
    if ok:
        try:
            import os

            from models import Backup

            from services.backup_runtime import format_backup_size_bytes

            bk_res = await ctx.db.execute(
                select(Backup)
                .where(Backup.server_id == ctx.server_id, Backup.profile_id == profile_id)
                .order_by(Backup.created_at.desc())
                .limit(1)
            )
            latest_bk = bk_res.scalar_one_or_none()
            if latest_bk is not None:
                fname = os.path.basename(latest_bk.path or "") or str(latest_bk.name or "")
                size_str = format_backup_size_bytes(int(latest_bk.size_bytes or 0))
                if fname:
                    detail_out["filename"] = fname
                if int(latest_bk.size_bytes or 0) > 0:
                    detail_out["size"] = size_str
        except Exception as exc:  # noqa: BLE001
            logger.debug("backup_run_profile metadata lookup skipped: %s", str(exc))
    return TaskExecResult(
        ok=bool(ok),
        message="backup_completed" if ok else "backup_failed",
        detail=detail_out,
    )


@register("clone_server")
async def _h_clone_server(ctx: TaskExecContext) -> TaskExecResult:
    """
    EN: Execute server clone automation task resolving name template and executing safe duplication.
    JA: 名前テンプレートを解決し、安全なデータ複製を実行するサーバークローンタスクハンドラ。
    """
    from models import MinecraftServer
    from sqlalchemy import select

    from services.server_clone_service import clone_server

    if not ctx.server_id:
        return TaskExecResult(ok=False, message="server_id_required")

    s_res = await ctx.db.execute(select(MinecraftServer).where(MinecraftServer.id == ctx.server_id))
    source_server = s_res.scalar_one_or_none()
    if not source_server:
        return TaskExecResult(ok=False, message="server_not_found")

    from .timezone_resolver import now_in_tz
    from .tz_utils import get_app_timezone

    raw_template = str(ctx.params.get("name_template") or "{server_name} - Clone").strip()
    app_tz = await get_app_timezone(ctx.db)
    today_str = now_in_tz(app_tz).strftime("%Y-%m-%d")
    target_name = (
        raw_template.replace("{server_name}", source_server.name)
        .replace("{date}", today_str)
        .replace("YYYY-MM-DD", today_str)
        .strip()
    )

    port_mode = str(ctx.params.get("port_mode") or "inherit").strip().lower()
    if port_mode not in ("inherit", "auto"):
        port_mode = "inherit"

    overwrite_existing = bool(ctx.params.get("overwrite_existing", True))
    copy_tags = bool(ctx.params.get("copy_tags", True))

    try:
        cloned = await clone_server(
            db=ctx.db,
            source_server_id=ctx.server_id,
            new_name=target_name,
            port_mode=port_mode,  # type: ignore[arg-type]
            copy_tags=copy_tags,
            overwrite_existing_by_name=overwrite_existing,
            current_user=None,
        )
        return TaskExecResult(
            ok=True,
            message="clone_completed",
            detail={
                "source_server_id": ctx.server_id,
                "cloned_server_id": cloned.id,
                "cloned_server_name": cloned.name,
                "port": cloned.port,
            },
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("clone_server task failed for server %s: %s", ctx.server_id, exc)
        return TaskExecResult(ok=False, message=f"clone_failed:{exc}")


@register("script")
async def _h_script(ctx: TaskExecContext) -> TaskExecResult:
    script = str(ctx.params.get("script") or "").strip()
    if not script:
        return TaskExecResult(ok=False, message="empty_script")
    shell = str(ctx.params.get("shell") or "bash").strip()
    working_dir = str(ctx.params.get("working_dir") or "").strip() or None

    if not working_dir and ctx.server_id:
        try:
            from models import MinecraftServer
            from sqlalchemy import select

            s_res = await ctx.db.execute(select(MinecraftServer).where(MinecraftServer.id == ctx.server_id))
            srv = s_res.scalar_one_or_none()
            if srv and srv.directory:
                working_dir = srv.directory
        except Exception:  # noqa: BLE001
            working_dir = None

    if shell in ("bash", "sh"):
        cmd = [shell, "-c", script]
    elif shell == "powershell":
        cmd = ["powershell", "-NoProfile", "-NonInteractive", "-Command", script]
    elif shell == "cmd":
        cmd = ["cmd", "/c", script]
    else:
        try:
            cmd = shlex.split(script)
        except Exception:  # noqa: BLE001
            return TaskExecResult(ok=False, message="invalid_script")

    try:
        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            cwd=working_dir,
        )
        stdout_b, stderr_b = await proc.communicate()
        exit_code = proc.returncode if proc.returncode is not None else -1
        return TaskExecResult(
            ok=(exit_code == 0),
            message=f"script_exit_{exit_code}",
            detail={
                "exit_code": exit_code,
                "stdout_tail": stdout_b[-4096:].decode("utf-8", errors="replace"),
                "stderr_tail": stderr_b[-4096:].decode("utf-8", errors="replace"),
            },
        )
    except Exception as exc:  # noqa: BLE001
        return TaskExecResult(ok=False, message=f"script_failed:{exc}")
