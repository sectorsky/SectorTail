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
from typing import Any, Callable, Optional

import database
from core.i18n_helper import _i18n_param
from core.logging import get_logger
from database import AsyncSessionLocal
from models import MinecraftServer
from sqlalchemy import select

from services import lifecycle_guard
from services.crash_guard_service import STATE_OPEN
from services.minecraft_control import find_active_port_conflict, find_conflicting_port_number, perform_server_start
from services.notification_service import NotificationService
from services.server_order_service import server_order_clauses
from services.server_orphan_recovery import inspect_port_holder
from services.server_process_probe import has_only_closing_connections, port_connection_states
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

# EN: How long to wait for a port that only holds connections of a server that has ended. Linux frees it after 60 seconds;
#     Windows can be set to take longer.
# JA: 終了したサーバーの接続だけが残るポートを待つ時間の上限。Linux は 60 秒で解放し、Windows では設定によって
#     それより長くかかる。
CLOSING_WAIT_SECONDS = 125.0
_CLOSING_POLL_SECONDS = 1.0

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


async def find_blocking_port(ports: list[int]) -> tuple[Optional[int], bool]:
    """
    EN: Return a port that is taken, and whether it becomes free on its own because only closing connections are left on
        it. A port that something is using comes first.
    JA: ふさがっているポートと、閉じている途中の接続だけが残っていて自然に空くかどうかを返す。何かが使用中のポートを
        優先して返す。
    """
    closing: Optional[int] = None
    for port in ports:
        if not is_port_in_use(port):
            continue
        # EN: The last connection may disappear between the two looks, so a port without a visible cause is tried again.
        # JA: 2 つの確認の間に最後の接続が消えることがあるため、原因の見えないポートはもう一度試す。
        if await asyncio.to_thread(has_only_closing_connections, port):
            closing = closing or port
        elif is_port_in_use(port):
            return port, False
    return closing, closing is not None


async def wait_for_ports_released(
    ports: list[int],
    *,
    timeout: float = 5.0,
    interval: float = 0.15,
    closing_timeout: float = CLOSING_WAIT_SECONDS,
    gave_up: Optional[Callable[[], bool]] = None,
) -> Optional[int]:
    """
    EN: Wait for ports to become free and return one that did not. `timeout` applies to ports that something is using, and
        `closing_timeout` to ports on which only connections of a server that has ended are left. Such a port must be
        waited for, because a server that does not share ports, like Bedrock, cannot listen on it. `gave_up` ends the wait.
    JA: ポートが空くのを待ち、空かなかったポートを返す。`timeout` は何かが使用中のポートに、`closing_timeout` は終了した
        サーバーの接続だけが残るポートに適用する。Bedrock のようにポートを共有しないサーバーは、接続が残る間は
        待ち受けられないため、空くまで待つ必要がある。`gave_up` が真を返すと待つのをやめる。
    """
    started = time.monotonic()
    step = max(0.02, interval)
    while (busy := find_first_busy_port(ports)) is not None:
        if gave_up is not None and gave_up():
            return busy
        waited = time.monotonic() - started
        if waited < timeout:
            await asyncio.sleep(min(step, max(0.01, timeout - waited)))
            continue
        blocking, closing = await find_blocking_port(ports)
        if blocking is None:
            return None
        if not closing or waited >= closing_timeout:
            if not closing or closing_timeout > 0:
                await _log_blocked_port(blocking, waited)
            return blocking
        if waited < timeout + _CLOSING_POLL_SECONDS:
            logger.info("Port %d still has connections that are being closed; waiting until it is free", blocking)
        await asyncio.sleep(_CLOSING_POLL_SECONDS)
    return None


async def _log_blocked_port(port: int, waited: float) -> None:
    states = await asyncio.to_thread(port_connection_states, port)
    holder = await asyncio.to_thread(inspect_port_holder, port)
    logger.warning(
        "Port %d is still taken after %.1f seconds: %s, used by %s",
        port,
        waited,
        ", ".join(sorted(set(states))) or "state unknown",
        holder.label if holder else "an unknown process",
    )


async def report_launch_failure(server: MinecraftServer, port: Optional[int]) -> None:
    """
    EN: Tell the user that a launch continued in the background did not succeed. `port` names a port that stayed taken.
    JA: 裏で続行していた起動が成功しなかったことを利用者へ知らせる。`port` は、空かなかったポート。
    """
    label = (server.display_name or server.name or str(server.id)).strip()
    message = f"server_launch_failed_port?port={port}" if port else "server_launch_failed"
    async with database.AsyncSessionLocal() as db:
        await NotificationService.create(
            db,
            type="server",
            title=f"i18n:notifications.server_launch_failed_title?server={_i18n_param(label)}",
            message=f"i18n:notifications.{message}",
            detail=json.dumps({"server_id": server.id, "server_name": label, "port": port}, ensure_ascii=False),
            server_id=server.id,
            status="failed",
            progress=100,
        )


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
        return await wait_for_ports_released(
            get_server_listening_ports(server), timeout=timeout, gave_up=lambda: lifecycle_guard.gave_up(server_id)
        )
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
