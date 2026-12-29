# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Boot-time orphaned Minecraft server recovery and graceful shutdown lifecycle coordination.
JA: 起動時の孤立 Minecraft サーバープロセス安全回収および終了時グレースフル停止連携サービス。
"""

from __future__ import annotations

import asyncio
import json
import os
from typing import Any, Optional

import psutil
from core.i18n_helper import _i18n_param
from core.logging import get_logger
from database import AsyncSessionLocal
from models import MinecraftServer
from sqlalchemy import select, update

from services.server_process_probe import (
    PortHolderInfo,
    _is_process_matching_server,
    _terminate_orphan_process_tree,
    clear_server_runtime_pid,
    inspect_port_holder,
    persist_server_runtime_pid,
)

logger = get_logger(__name__)

__all__ = [
    "PortHolderInfo",
    "_is_process_matching_server",
    "_terminate_orphan_process_tree",
    "clear_server_runtime_pid",
    "inspect_port_holder",
    "persist_server_runtime_pid",
    "reconcile_orphaned_servers_on_boot",
    "stop_managed_servers_on_shutdown",
]


async def stop_managed_servers_on_shutdown(timeout_per_server: float = 12.0) -> int:
    """
    EN: Gracefully stop all active managed Minecraft servers in parallel during backend shutdown.
    JA: バックエンド終了時に管理下の稼働中サーバーを並列で安全停止し、ソケットとロックを解放する。
    """
    from services.minecraft import MinecraftManager

    targets: list[tuple[str, Any]] = []
    for srv_id, proc in list(MinecraftManager.all().items()):
        sub = getattr(proc, "process", None)
        active_state = getattr(proc, "status", "") in ("running", "starting", "stopping")
        live_sub = sub is not None and getattr(sub, "returncode", None) is None
        if active_state or live_sub:
            targets.append((srv_id, proc))
    if not targets:
        return 0

    logger.info("Stopping %d active Minecraft server(s) cleanly before backend shutdown...", len(targets))

    async def _stop_one(srv_id: str, proc: Any) -> str:
        try:
            await asyncio.wait_for(proc.stop(timeout=timeout_per_server), timeout=timeout_per_server + 6.0)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Graceful shutdown timed out for server %s, forcing stop: %s", srv_id, exc)
            try:
                await proc.force_kill()
            except Exception:  # noqa: BLE001
                pass
        return srv_id

    stopped_ids = await asyncio.gather(*(_stop_one(sid, p) for sid, p in targets), return_exceptions=False)
    try:
        async with AsyncSessionLocal() as session:
            await session.execute(
                update(MinecraftServer)
                .where(MinecraftServer.id.in_(stopped_ids))
                .values(status="stopped", last_pid=None, last_pid_create_time=None)
            )
            await session.commit()
    except Exception as exc:  # noqa: BLE001
        logger.warning("Failed to synchronize stopped server DB state during shutdown: %s", exc)
    return len(stopped_ids)


def _find_orphan_candidates(
    server: MinecraftServer,
    all_procs: Optional[list[psutil.Process]],
) -> tuple[list[psutil.Process], Optional[list[psutil.Process]]]:
    """
    EN: Identify live orphan OS processes belonging to a server using persisted PID and directory fallback.
    JA: 永続化 PID およびサーバーディレクトリ照合により、対象サーバーの生存孤立プロセス群を特定する。
    """
    matched: dict[int, psutil.Process] = {}
    last_pid = getattr(server, "last_pid", None)
    if last_pid:
        try:
            cand = psutil.Process(int(last_pid))
            if _is_process_matching_server(
                cand,
                server,
                expected_create_time=getattr(server, "last_pid_create_time", None),
                require_cwd_match=False,
            ):
                matched[cand.pid] = cand
        except (psutil.NoSuchProcess, psutil.AccessDenied, ValueError, OSError):
            pass

    srv_dir = getattr(server, "directory", "") or ""
    if not matched and srv_dir and os.path.isdir(srv_dir):
        if all_procs is None:
            try:
                all_procs = list(psutil.process_iter(["pid", "name"]))
            except (psutil.Error, OSError):
                all_procs = []
        for cand in all_procs:
            if _is_process_matching_server(cand, server, require_cwd_match=True):
                matched[cand.pid] = cand
    return list(matched.values()), all_procs


async def reconcile_orphaned_servers_on_boot(
    grace_timeout: float = 15.0,
    db: Optional[Any] = None,
) -> list[str]:
    """
    EN: Detect and safely recover orphaned server processes surviving a prior forced backend shutdown.
    JA: バックエンドの強制終了後に OS 上へ残存した孤立サーバープロセスを安全に特定・停止し、起動前状態を整合させる。
    """
    from services.minecraft import MinecraftManager
    from services.notification_service import NotificationService
    from services.server_lifecycle_service import get_server_listening_ports, wait_for_ports_released

    async def _run_with_session(session: Any) -> list[str]:
        res = await session.execute(select(MinecraftServer))
        servers = list(res.scalars().all())
        if not servers:
            return []

        all_procs: Optional[list[psutil.Process]] = None
        recovered_targets: list[tuple[MinecraftServer, list[psutil.Process], str]] = []
        stale_pid_ids: list[str] = []

        for srv in servers:
            tracked = MinecraftManager.get(srv.id)
            if tracked is not None and getattr(tracked, "status", "") in ("running", "starting", "stopping"):
                continue
            procs_list, all_procs = _find_orphan_candidates(srv, all_procs)
            if procs_list:
                try:
                    pname = procs_list[0].name() or ""
                except (psutil.Error, OSError):
                    pname = ""
                holder_lbl = f"{pname} (PID {procs_list[0].pid})" if pname else f"PID {procs_list[0].pid}"
                recovered_targets.append((srv, procs_list, holder_lbl))
            elif getattr(srv, "last_pid", None) is not None:
                stale_pid_ids.append(srv.id)

        async def _recover_one(srv: MinecraftServer, procs_list: list[psutil.Process], holder_lbl: str) -> bool:
            logger.warning("Recovering orphaned server '%s' (%s): %s", srv.name, srv.id, holder_lbl)
            stopped = True
            for p in procs_list:
                if not await _terminate_orphan_process_tree(p, srv, grace_timeout):
                    stopped = False
            # EN: SectorTail is still starting here. The automatic start waits for closing connections itself.
            # JA: ここでは SectorTail 本体が起動中のため長く待たない。閉じている途中の接続は、自動起動の側で待つ。
            await wait_for_ports_released(
                get_server_listening_ports(srv), timeout=3.0, interval=0.25, closing_timeout=0.0
            )
            return stopped

        recovered_ids: list[str] = []
        if recovered_targets:
            outcomes = await asyncio.gather(
                *(_recover_one(srv, plist, lbl) for srv, plist, lbl in recovered_targets),
                return_exceptions=True,
            )
            for (srv, plist, lbl), outcome in zip(recovered_targets, outcomes, strict=True):
                if outcome is not True:
                    logger.error(
                        "Failed to fully stop orphaned process %s for server '%s' (%s): %s",
                        lbl,
                        srv.name,
                        srv.id,
                        outcome,
                    )
                    continue
                recovered_ids.append(srv.id)
                srv.last_pid = None
                srv.last_pid_create_time = None
                srv.status = "stopped"
                server_label = getattr(srv, "display_name", None) or srv.name
                await NotificationService.create(
                    session,
                    type="server",
                    title=f"i18n:notifications.orphan_recovered_title?server={_i18n_param(server_label)}",
                    message=(
                        f"i18n:notifications.orphan_recovered_body"
                        f"?server={_i18n_param(server_label)}&process={_i18n_param(lbl)}"
                    ),
                    detail=json.dumps(
                        {
                            "reason": "orphan_recovered",
                            "server_id": srv.id,
                            "server_name": server_label,
                            "pid": plist[0].pid,
                            "process": lbl,
                        },
                        ensure_ascii=False,
                    ),
                    server_id=srv.id,
                    status="success",
                    progress=100,
                )

        if stale_pid_ids:
            await session.execute(
                update(MinecraftServer)
                .where(MinecraftServer.id.in_(stale_pid_ids))
                .values(last_pid=None, last_pid_create_time=None)
            )
        if recovered_ids or stale_pid_ids:
            await session.commit()
        return recovered_ids

    if db is not None:
        return await _run_with_session(db)
    async with AsyncSessionLocal() as session:
        return await _run_with_session(session)
