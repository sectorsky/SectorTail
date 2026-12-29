# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Low-level host process inspection, port-holder diagnostics, runtime PID persistence, and tree termination helpers.
JA: ホスト OS プロセス検証、ポート占有元診断、稼働 PID 永続化、およびプロセスツリー停止ヘルパー。
"""

from __future__ import annotations

import asyncio
import os
import socket
import time
from dataclasses import dataclass
from typing import Any, Optional

import psutil
from core.logging import get_logger
from database import AsyncSessionLocal
from models import MinecraftServer
from sqlalchemy import update

logger = get_logger(__name__)

_RUNTIME_TOKENS: tuple[str, ...] = (
    "java",
    "javaw",
    "bedrock_server",
    "geyser",
    "viaproxy",
    "velocity",
    "waterfall",
    "bungeecord",
    "paper",
    "purpur",
    "folia",
    "fabric",
    "forge",
    "neoforge",
    "youer",
    "node",
    "dotnet",
)


@dataclass(frozen=True)
class PortHolderInfo:
    """
    EN: Metadata describing a host OS process currently occupying a server listening port.
    JA: サーバー待受ポートを占有しているホスト OS プロセスの診断メタデータ。
    """

    pid: int
    name: str
    is_same_server: bool

    @property
    def label(self) -> str:
        """
        EN: Format human-readable process name and PID label for notifications and diagnostics.
        JA: 通知および診断表示向けの人間可読なプロセス名・PID ラベルを整形する。
        """
        clean_name = (self.name or "").strip()
        return f"{clean_name} (PID {self.pid})" if clean_name else f"PID {self.pid}"


def norm_dir(path: Optional[str]) -> str:
    """
    EN: Normalize a filesystem directory path resolving symlinks and OS case rules.
    JA: シンボリックリンクと OS の大文字小文字規則を正規化してディレクトリパスを統一する。
    """
    if not path:
        return ""
    try:
        return os.path.normcase(os.path.realpath(path))
    except OSError:
        return os.path.normcase(os.path.abspath(path))


def _proc_matches_runtime(proc: psutil.Process, server: Any) -> bool:
    try:
        pname = (proc.name() or "").lower()
    except (psutil.Error, OSError):
        pname = ""
    try:
        cmdline = " ".join(proc.cmdline() or []).lower()
    except (psutil.Error, OSError):
        cmdline = ""
    tokens = list(_RUNTIME_TOKENS)
    for attr in ("launch_file", "jar_file"):
        val = (getattr(server, attr, "") or "").strip().lower()
        if val:
            tokens.append(os.path.basename(val))
    return any(tok in pname or tok in cmdline for tok in tokens)


def _is_process_matching_server(
    proc: psutil.Process,
    server: Any,
    *,
    expected_create_time: Optional[float] = None,
    require_cwd_match: bool = False,
) -> bool:
    """
    EN: Strictly verify that a host OS process belongs to the given managed server instance.
    JA: 指定された OS プロセスが対象管理サーバーの実行プロセスであることを誤判定なく厳密に検証する。
    """
    try:
        if proc.pid == os.getpid() or not proc.is_running():
            return False
        if proc.status() == getattr(psutil, "STATUS_ZOMBIE", "zombie"):
            return False
        if hasattr(os, "getuid") and hasattr(proc, "uids"):
            try:
                if proc.uids().real != os.getuid():
                    return False
            except (psutil.AccessDenied, NotImplementedError):
                pass
        if expected_create_time is not None:
            if abs(float(proc.create_time()) - float(expected_create_time)) >= 2.0:
                return False
        server_dir = getattr(server, "directory", "") or ""
        norm_srv = norm_dir(server_dir) if server_dir and os.path.isdir(server_dir) else ""
        try:
            proc_cwd = norm_dir(proc.cwd())
        except (psutil.AccessDenied, NotImplementedError, OSError):
            proc_cwd = ""
        if require_cwd_match:
            return bool(norm_srv and proc_cwd == norm_srv and _proc_matches_runtime(proc, server))
        if norm_srv and proc_cwd:
            if proc_cwd == norm_srv:
                return True
            try:
                cmdline = " ".join(proc.cmdline() or [])
                return server_dir in cmdline or norm_srv in os.path.normcase(cmdline)
            except (psutil.Error, OSError):
                return False
        return expected_create_time is not None and _proc_matches_runtime(proc, server)
    except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess, OSError):
        return False


async def persist_server_runtime_pid(server_id: str, pid: Optional[int]) -> None:
    """
    EN: Persist active server PID and OS creation timestamp to support safe post-crash recovery.
    JA: 強制終了後の安全なプロセス回収に備え、稼働中サーバーの PID と生成時刻を DB へ永続化する。
    """
    if not server_id or not pid:
        return
    try:
        create_time: Optional[float] = float(psutil.Process(int(pid)).create_time())
    except (psutil.Error, OSError, TypeError, ValueError):
        create_time = None
    try:
        async with AsyncSessionLocal() as session:
            await session.execute(
                update(MinecraftServer)
                .where(MinecraftServer.id == server_id)
                .values(last_pid=int(pid), last_pid_create_time=create_time)
            )
            await session.commit()
    except Exception as exc:  # noqa: BLE001
        logger.debug("Skipped persisting runtime PID for %s: %s", server_id, exc)


async def clear_server_runtime_pid(server_id: str) -> None:
    """
    EN: Clear persisted runtime PID metadata once a server exits or completes shutdown.
    JA: サーバーの停止または終了検知に伴い、DB に保持された稼働 PID 情報をクリアする。
    """
    if not server_id:
        return
    try:
        async with AsyncSessionLocal() as session:
            await session.execute(
                update(MinecraftServer)
                .where(MinecraftServer.id == server_id)
                .values(last_pid=None, last_pid_create_time=None)
            )
            await session.commit()
    except Exception as exc:  # noqa: BLE001
        logger.debug("Skipped clearing runtime PID for %s: %s", server_id, exc)


def inspect_port_holder(port: int, server: Optional[Any] = None) -> Optional[PortHolderInfo]:
    """
    EN: Best-effort identification of the host process binding a conflicted port without failing on OS limits.
    JA: 競合ポートを占有中のホストプロセスを可能な範囲で特定する（OS 権限制限時は安全に None を返す）。
    """
    listen_status = getattr(psutil, "CONN_LISTEN", "LISTEN")
    server_dir = getattr(server, "directory", "") or "" if server else ""
    norm_srv = norm_dir(server_dir) if server_dir and os.path.isdir(server_dir) else ""
    fallback: Optional[PortHolderInfo] = None
    try:
        conns = psutil.net_connections(kind="inet")
    except (psutil.AccessDenied, PermissionError, NotImplementedError, OSError):
        return None
    for conn in conns:
        laddr = getattr(conn, "laddr", None)
        pid = getattr(conn, "pid", None)
        if not laddr or not pid or getattr(laddr, "port", None) != int(port):
            continue
        is_tcp_listen = getattr(conn, "type", None) == socket.SOCK_STREAM and getattr(conn, "status", "") in (
            listen_status,
            "LISTEN",
        )
        if not (is_tcp_listen or getattr(conn, "type", None) == socket.SOCK_DGRAM):
            continue
        try:
            proc = psutil.Process(int(pid))
            pname = proc.name() or ""
            same = False
            if norm_srv:
                try:
                    same = norm_dir(proc.cwd()) == norm_srv
                except (psutil.AccessDenied, NotImplementedError, OSError):
                    same = False
            info = PortHolderInfo(pid=int(pid), name=pname, is_same_server=same)
            if same:
                return info
            if fallback is None:
                fallback = info
        except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess, OSError):
            continue
    return fallback


# EN: States of a TCP connection that both programs are done with and only the system still tracks.
# JA: 双方のプログラムが使い終え、OS だけが管理を続けている TCP 接続の状態。
_CLOSING_STATES = frozenset(
    {psutil.CONN_FIN_WAIT1, psutil.CONN_FIN_WAIT2, psutil.CONN_TIME_WAIT, psutil.CONN_CLOSING, psutil.CONN_LAST_ACK}
)


def port_connection_states(port: int) -> list[str]:
    """
    EN: States of everything the system knows about on a port, with "UDP" for UDP sockets. Empty when nothing is there or
        the system does not tell.
    JA: OS が把握している、ポート上のすべての接続と待ち受けの状態。UDP のソケットは "UDP" とする。何もない場合と、
        OS が情報を開示しない場合は空になる。
    """
    try:
        connections = psutil.net_connections(kind="inet")
    except (psutil.Error, NotImplementedError, OSError):
        return []
    return [
        "UDP" if conn.type == socket.SOCK_DGRAM else str(conn.status)
        for conn in connections
        if conn.laddr and conn.laddr.port == port
    ]


def has_only_closing_connections(port: int) -> bool:
    """
    EN: Whether a port is taken by nothing but connections of a program that has ended. The system frees such a port on
        its own, after 60 seconds on Linux.
    JA: 終了したプログラムの接続だけがポートに残っているかを返す。この場合、ポートは OS が自動で解放する
        （Linux では 60 秒後）。
    """
    states = port_connection_states(port)
    return bool(states) and _CLOSING_STATES.issuperset(states)


async def _wait_psutil_exit(procs: list[psutil.Process], timeout: float) -> bool:
    deadline = time.monotonic() + max(0.0, timeout)
    zombie_state = getattr(psutil, "STATUS_ZOMBIE", "zombie")
    while time.monotonic() < deadline:
        alive = False
        for p in procs:
            try:
                if p.is_running() and p.status() != zombie_state:
                    alive = True
                    break
            except (psutil.NoSuchProcess, psutil.ZombieProcess):
                continue
            except (psutil.AccessDenied, OSError):
                alive = True
                break
        if not alive:
            return True
        await asyncio.sleep(min(0.25, max(0.05, deadline - time.monotonic())))
    return False


async def _terminate_orphan_process_tree(proc: psutil.Process, server: Any, grace_timeout: float) -> bool:
    """
    EN: Shut down an orphaned server process tree via RCON when available, then SIGTERM with SIGKILL fallback.
    JA: 孤立サーバープロセスツリーを RCON（利用可能時）および SIGTERM でワールド保存停止し、タイムアウト時のみ強制停止する。
    """
    from services.metrics_probe import rcon_execute
    from services.server_properties import read_rcon_config_from_server

    tree: list[psutil.Process] = [proc]
    try:
        for ch in proc.children(recursive=True):
            if ch.pid != proc.pid:
                tree.append(ch)
    except (psutil.Error, OSError):
        pass

    rcon_cfg = read_rcon_config_from_server(server)
    if rcon_cfg is not None:
        host, rcon_port, rcon_password = rcon_cfg
        stype = (getattr(server, "server_type", "") or "").lower()
        stop_cmd = (
            "end"
            if stype in ("bungeecord", "waterdogpe")
            else ("shutdown" if stype == "velocity" else ("exit" if stype == "mc_xbox_broadcast" else "stop"))
        )
        try:
            _, rerr = await rcon_execute(host, rcon_port, rcon_password, stop_cmd, timeout=3.0)
            if not rerr and await _wait_psutil_exit([proc], min(grace_timeout, 8.0)):
                return True
        except Exception:  # noqa: BLE001
            pass

    for target in reversed(tree):
        try:
            target.terminate()
        except (psutil.NoSuchProcess, psutil.AccessDenied, OSError):
            pass
    if await _wait_psutil_exit([proc], grace_timeout):
        return True

    for target in reversed(tree):
        try:
            target.kill()
        except (psutil.NoSuchProcess, psutil.AccessDenied, OSError):
            pass
    return await _wait_psutil_exit([proc], 5.0)
