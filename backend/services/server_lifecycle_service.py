# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Server lifecycle coordination service handling boot-time auto-start and port availability checks.
JA: 起動時自動起動およびネットワークポート空き状態の検証を統括するサーバーライフサイクル管理サービス。
"""

from __future__ import annotations

import asyncio
import errno
import json
import socket
import time
from typing import Any, Optional

from core.i18n_helper import _i18n_param
from core.logging import get_logger
from database import AsyncSessionLocal
from models import MinecraftServer
from sqlalchemy import select

from services.crash_guard_service import STATE_OPEN
from services.minecraft_control import find_active_port_conflict, find_conflicting_port_number, perform_server_start
from services.notification_service import NotificationService
from services.server_order_service import server_order_clauses
from services.server_orphan_recovery import inspect_port_holder
from services.server_properties import _RCON_DEFAULT_PORT, NON_LISTENING_TYPES, PROXY_OR_AUX_TYPES

logger = get_logger(__name__)

# EN: Cross-platform socket error codes indicating a port is already bound.
# JA: OS を問わずポートが既に使用中であることを示すソケットエラーコード集合。
_ADDR_IN_USE_ERRNOS: tuple[int, ...] = tuple(
    code
    for code in (
        getattr(errno, "EADDRINUSE", None),
        getattr(errno, "WSAEADDRINUSE", None),
        98,
        48,
        10048,
    )
    if isinstance(code, int)
)

_NON_RCON_TYPES: tuple[str, ...] = ("bedrock", *PROXY_OR_AUX_TYPES)


def _try_bind_busy(
    family: int,
    sock_type: int,
    addr: tuple[str, int],
    *,
    reuse_addr: bool,
    ipv6_only: bool,
    strict_all_os_errors: bool,
) -> bool:
    """
    EN: Probe a single socket family/protocol tuple to determine whether binding fails due to port occupancy.
    JA: 単一のソケットファミリ・プロトコル組でバインド試行を行い、ポート使用中による失敗かを判定する。
    """
    with socket.socket(family, sock_type) as sock:
        # EN: Windows SO_REUSEADDR allows binding over active listeners, so enforce SO_EXCLUSIVEADDRUSE instead.
        # JA: Windows の SO_REUSEADDR は稼働中ソケットへの重複バインドを許容するため、SO_EXCLUSIVEADDRUSE を使用する。
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        elif reuse_addr:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        if ipv6_only and hasattr(socket, "IPPROTO_IPV6") and hasattr(socket, "IPV6_V6ONLY"):
            try:
                sock.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 1)
            except OSError:
                pass
        try:
            sock.bind(addr)
        except OSError as exc:
            if strict_all_os_errors:
                return True
            if exc.errno in _ADDR_IN_USE_ERRNOS or isinstance(exc, PermissionError):
                return True
    return False


def is_port_in_use(port: int, host: str = "0.0.0.0") -> bool:
    """
    EN: Check whether a local TCP or UDP port is already bound across IPv4 and IPv6 wildcard/loopback interfaces.
    JA: 指定ポートが IPv4/IPv6 のワイルドカードおよびループバック上で TCP/UDP のいずれかにより使用中かを検証する。
    """
    try:
        port_int = int(port)
    except (TypeError, ValueError):
        return True
    if not (1 <= port_int <= 65535):
        return True

    # EN: UDP checks omit SO_REUSEADDR so bound Bedrock/Crossplay datagram sockets are reliably detected across OSes.
    # JA: UDP 検査では SO_REUSEADDR を無効化し、OS 差異によるバインド済み Bedrock/Crossplay ポートの見落としを防ぐ。
    if ":" in host and hasattr(socket, "AF_INET6"):
        if _try_bind_busy(
            socket.AF_INET6,
            socket.SOCK_STREAM,
            (host, port_int),
            reuse_addr=True,
            ipv6_only=False,
            strict_all_os_errors=True,
        ):
            return True
        return _try_bind_busy(
            socket.AF_INET6,
            socket.SOCK_DGRAM,
            (host, port_int),
            reuse_addr=False,
            ipv6_only=False,
            strict_all_os_errors=True,
        )

    if _try_bind_busy(
        socket.AF_INET,
        socket.SOCK_STREAM,
        (host, port_int),
        reuse_addr=True,
        ipv6_only=False,
        strict_all_os_errors=True,
    ):
        return True
    if _try_bind_busy(
        socket.AF_INET,
        socket.SOCK_DGRAM,
        (host, port_int),
        reuse_addr=False,
        ipv6_only=False,
        strict_all_os_errors=True,
    ):
        return True

    # EN: Probe loopback and IPv6-only addresses on wildcard checks because Windows separates loopback from 0.0.0.0 bindings.
    # JA: Windows は 0.0.0.0 とループバック待受を分離管理するため、ワイルドカード指定時はループバックと IPv6 も検証する。
    if host in ("0.0.0.0", ""):
        if _try_bind_busy(
            socket.AF_INET,
            socket.SOCK_STREAM,
            ("127.0.0.1", port_int),
            reuse_addr=True,
            ipv6_only=False,
            strict_all_os_errors=False,
        ):
            return True
        if _try_bind_busy(
            socket.AF_INET,
            socket.SOCK_DGRAM,
            ("127.0.0.1", port_int),
            reuse_addr=False,
            ipv6_only=False,
            strict_all_os_errors=False,
        ):
            return True

    if host in ("0.0.0.0", "") and hasattr(socket, "AF_INET6"):
        for v6_addr in ("::", "::1"):
            if _try_bind_busy(
                socket.AF_INET6,
                socket.SOCK_STREAM,
                (v6_addr, port_int),
                reuse_addr=True,
                ipv6_only=True,
                strict_all_os_errors=False,
            ):
                return True
            if _try_bind_busy(
                socket.AF_INET6,
                socket.SOCK_DGRAM,
                (v6_addr, port_int),
                reuse_addr=False,
                ipv6_only=True,
                strict_all_os_errors=False,
            ):
                return True

    return False


def get_server_listening_ports(server: Any) -> list[int]:
    """
    EN: Resolve ordered unique listening port numbers used by a server instance based on its edition.
    JA: サーバーエディションの仕様に基づき、起動時に待受対象となる一意なポート番号一覧を解決する。
    """
    stype = (getattr(server, "server_type", "") or "").lower()
    if stype in NON_LISTENING_TYPES:
        return []

    ports: list[int] = []

    def _append_unique(raw: Any) -> None:
        if raw is None:
            return
        try:
            val = int(raw)
        except (TypeError, ValueError):
            return
        if val not in ports:
            ports.append(val)

    primary = getattr(server, "port", None)
    _append_unique(primary)

    secondary = getattr(server, "port_secondary", None)
    if secondary is not None:
        _append_unique(secondary)
    elif stype == "bedrock" and primary is not None:
        try:
            bed_v6 = int(primary) + 1
            if 1 <= bed_v6 <= 65535:
                _append_unique(bed_v6)
        except (TypeError, ValueError):
            pass

    if bool(getattr(server, "rcon_enabled", False)) and stype not in _NON_RCON_TYPES:
        rcon_port = getattr(server, "rcon_port", None)
        _append_unique(rcon_port if rcon_port is not None else _RCON_DEFAULT_PORT)

    return ports


def find_first_busy_port(ports: list[int]) -> Optional[int]:
    """
    EN: Return the first port number currently occupied on the host OS, or None if all are available.
    JA: ホスト OS 上で既に使用中の最初のポート番号を返し、すべて利用可能であれば None を返す。
    """
    for port in ports:
        if is_port_in_use(port):
            return port
    return None


async def wait_for_ports_released(
    ports: list[int],
    *,
    timeout: float = 5.0,
    interval: float = 0.15,
) -> Optional[int]:
    """
    EN: Poll host sockets briefly after stopping a server so kernel teardown finishes before restart checks.
    JA: サーバー停止直後のカーネルによるソケット解放完了を待機し、解放後も使用中のポートがあればその番号を返す。
    """
    if not ports:
        return None

    busy = find_first_busy_port(ports)
    if busy is None:
        return None

    deadline = time.monotonic() + max(0.0, timeout)
    step = max(0.02, interval)
    while time.monotonic() < deadline:
        await asyncio.sleep(min(step, max(0.01, deadline - time.monotonic())))
        busy = find_first_busy_port(ports)
        if busy is None:
            return None
    return busy


async def wait_for_server_ports_by_id(server_id: str, *, timeout: float = 5.0) -> Optional[int]:
    """
    EN: Resolve a server's listening ports from DB by ID and wait for OS sockets to become available.
    JA: サーバー ID から待受ポート群を DB 解決し、OS ソケットが解放されるまで待機する。
    """
    if not server_id:
        return None
    try:
        async with AsyncSessionLocal() as session:
            res = await session.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
            server = res.scalar_one_or_none()
        if not server:
            return None
        return await wait_for_ports_released(get_server_listening_ports(server), timeout=timeout)
    except Exception as exc:  # noqa: BLE001
        logger.debug("wait_for_server_ports_by_id skipped for %s: %s", server_id, exc)
        return None


async def _auto_start_single_server(session: Any, server: MinecraftServer) -> None:
    """
    EN: Validate managed and OS port availability before starting a single auto-start server entry.
    JA: 自動起動対象サーバー 1 件について管理サーバー間および OS ポート空きを検証してから起動する。
    """
    server_label = (getattr(server, "display_name", None) or server.name or str(server.id)).strip()
    if server.crash_guard_state == STATE_OPEN:
        logger.warning("Skipping boot auto-start for server '%s' (%s): crash guard is open", server.name, server.id)
        await NotificationService.create(
            session,
            type="server_auto_start",
            title=f"i18n:notifications.auto_start_skipped_title?server={_i18n_param(server_label)}",
            message=f"i18n:notifications.auto_start_skipped_crash_guard?server={_i18n_param(server_label)}",
            detail=json.dumps(
                {"reason": "crash_guard_open", "server_id": server.id, "server_name": server_label},
                ensure_ascii=False,
            ),
            server_id=server.id,
            status="failed",
            progress=100,
        )
        await session.commit()
        return

    # EN: Check for active port conflicts with running managed servers.
    # JA: 稼働中の他サーバーとのポート競合検査。
    conflict = await find_active_port_conflict(session, server)
    if conflict is not None:
        conflict_label = (getattr(conflict, "display_name", None) or conflict.name or str(conflict.id)).strip()
        conflict_port = find_conflicting_port_number(server, conflict)
        logger.warning(
            "Skipping boot auto-start for server '%s' (%s): port %d conflicts with active server '%s'",
            server.name,
            server.id,
            conflict_port,
            conflict.name,
        )
        await NotificationService.create(
            session,
            type="server_auto_start",
            title=f"i18n:notifications.auto_start_skipped_title?server={_i18n_param(server_label)}",
            message=(
                f"i18n:notifications.auto_start_skipped_conflict?server={_i18n_param(server_label)}"
                f"&port={conflict_port}&conflict={_i18n_param(conflict_label)}"
            ),
            detail=json.dumps(
                {
                    "reason": "port_conflict",
                    "server_id": server.id,
                    "server_name": server_label,
                    "port": conflict_port,
                    "conflict_server_id": conflict.id,
                    "conflict_server_name": conflict_label,
                },
                ensure_ascii=False,
            ),
            server_id=server.id,
            status="failed",
            progress=100,
        )
        await session.commit()
        return

    listening_ports = get_server_listening_ports(server)
    busy_port = find_first_busy_port(listening_ports)
    if busy_port is not None:
        # EN: Wait briefly in case a previous backend restart is still releasing host sockets.
        # JA: 直前の再起動によるソケット解放途上の誤判定を防ぐため、短時間の解放待機を挟んで再検証する。
        busy_port = await wait_for_ports_released(listening_ports, timeout=3.0, interval=0.25)

    if busy_port is not None:
        holder = inspect_port_holder(busy_port, server)
        logger.warning(
            "Skipping boot auto-start for server '%s' (%s): port %d is already bound by host (%s)",
            server.name,
            server.id,
            busy_port,
            holder.label if holder else "unknown",
        )
        if holder is not None and holder.is_same_server:
            reason = "already_running"
            message = (
                f"i18n:notifications.auto_start_skipped_already_running?server={_i18n_param(server_label)}"
                f"&port={busy_port}&process={_i18n_param(holder.label)}"
            )
        elif holder is not None:
            reason = "port_in_use"
            message = (
                f"i18n:notifications.auto_start_skipped_port_in_use_by?server={_i18n_param(server_label)}"
                f"&port={busy_port}&process={_i18n_param(holder.label)}"
            )
        else:
            reason = "port_in_use"
            message = (
                f"i18n:notifications.auto_start_skipped_port_in_use?server={_i18n_param(server_label)}"
                f"&port={busy_port}"
            )
        detail_payload: dict[str, Any] = {
            "reason": reason,
            "server_id": server.id,
            "server_name": server_label,
            "port": busy_port,
        }
        if holder is not None:
            detail_payload["holder_pid"] = holder.pid
            detail_payload["holder_name"] = holder.name
            detail_payload["same_server"] = holder.is_same_server
        await NotificationService.create(
            session,
            type="server_auto_start",
            title=f"i18n:notifications.auto_start_skipped_title?server={_i18n_param(server_label)}",
            message=message,
            detail=json.dumps(detail_payload, ensure_ascii=False),
            server_id=server.id,
            status="failed",
            progress=100,
        )
        await session.commit()
        return

    res = await perform_server_start(session, server.id, unattended=True)
    if res.ok:
        logger.info("Boot auto-started server '%s' (%s)", server.name, server.id)
    else:
        logger.warning(
            "Boot auto-start failed for server '%s' (%s): %s",
            server.name,
            server.id,
            res.message,
        )


async def auto_start_servers_on_boot(db: Optional[Any] = None) -> None:
    """
    EN: Background task executed during backend startup to launch configured servers sequentially with port safety.
    JA: バックエンド起動時に実行され、ポート競合を安全に回避しながら自動起動対象サーバーを順次起動するバックグラウンドタスク。
    """
    logger.info("Checking servers configured for automatic startup on boot...")
    try:
        if db is not None:
            result = await db.execute(
                select(MinecraftServer)
                .where(MinecraftServer.auto_start_on_boot)
                .order_by(*server_order_clauses())
            )
            servers = list(result.scalars().all())
        else:
            async with AsyncSessionLocal() as session:
                result = await session.execute(
                    select(MinecraftServer)
                    .where(MinecraftServer.auto_start_on_boot)
                    .order_by(*server_order_clauses())
                )
                servers = list(result.scalars().all())

        if not servers:
            logger.info("No servers configured for auto-start on boot.")
            return

        logger.info("Found %d server(s) configured for auto-start on boot.", len(servers))

        for server in servers:
            if db is not None:
                await _auto_start_single_server(db, server)
            else:
                async with AsyncSessionLocal() as session:
                    await _auto_start_single_server(session, server)

            await asyncio.sleep(1.5)

    except Exception as exc:  # noqa: BLE001
        logger.error("Unexpected error in auto_start_servers_on_boot: %s", exc)
