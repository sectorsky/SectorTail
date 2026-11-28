# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Tests for graceful shutdown stopping, abrupt-exit orphan process recovery, PID guards, and supervisor wait windows.
JA: 終了時グレースフル停止、強制終了後の孤立プロセス回収、誤爆防止ガード、およびスーパーバイザー停止猶予のテスト。
"""

from __future__ import annotations

import json
import os
from types import SimpleNamespace
from unittest.mock import AsyncMock

import psutil
import pytest
from models import Base, MinecraftServer, Notification
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine


class _FakePsutilProc:
    """
    EN: Minimal psutil.Process double supporting PID, create_time, cwd, cmdline, children, terminate, and kill hooks.
    JA: psutil.Process の PID・生成時刻・cwd・コマンドライン・子プロセス停止挙動を再現するテストダブル。
    """

    def __init__(
        self,
        pid: int,
        *,
        name: str = "java",
        cwd: str = "",
        cmdline: list[str] | None = None,
        create_time: float = 1000.0,
        uid: int | None = None,
        children: list[_FakePsutilProc] | None = None,
        exit_on_terminate: bool = True,
        exit_on_rcon: bool = False,
    ) -> None:
        self.pid = pid
        self._name = name
        self._cwd = cwd
        self._cmdline = cmdline or [name, "-jar", "paper.jar"]
        self._create_time = create_time
        self._uid = os.getuid() if (uid is None and hasattr(os, "getuid")) else uid
        self._children = children or []
        self._exit_on_terminate = exit_on_terminate
        self._exit_on_rcon = exit_on_rcon
        self.alive = True
        self.terminated = False
        self.killed = False

    def is_running(self) -> bool:
        return self.alive

    def status(self) -> str:
        return "running"

    def name(self) -> str:
        return self._name

    def cwd(self) -> str:
        return self._cwd

    def cmdline(self) -> list[str]:
        return list(self._cmdline)

    def create_time(self) -> float:
        return self._create_time

    def uids(self):
        return SimpleNamespace(real=self._uid)

    def children(self, recursive: bool = False):
        return list(self._children)

    def terminate(self) -> None:
        self.terminated = True
        if self._exit_on_terminate:
            self.alive = False

    def kill(self) -> None:
        self.killed = True
        self.alive = False


@pytest.mark.anyio
async def test_stop_managed_servers_on_shutdown_stops_active_and_syncs_db(tmp_path, monkeypatch):
    """
    EN: Verify backend shutdown stops managed servers concurrently, escalates timeouts to force_kill, and clears DB PID.
    JA: バックエンド終了時に稼働サーバーを並列停止し、タイムアウト時 force_kill と DB の PID クリアを行うことを検証する。
    """
    from services.minecraft import MinecraftManager
    from services.server_orphan_recovery import stop_managed_servers_on_shutdown

    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'shutdown.db'}")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    session_factory = async_sessionmaker(engine, expire_on_commit=False)

    async with session_factory() as s:
        s.add_all(
            [
                MinecraftServer(
                    id="srv-sd-1",
                    name="Graceful",
                    port=25601,
                    status="running",
                    last_pid=10101,
                    last_pid_create_time=500.0,
                    directory=str(tmp_path),
                ),
                MinecraftServer(
                    id="srv-sd-2",
                    name="Hung",
                    port=25602,
                    status="running",
                    last_pid=10102,
                    last_pid_create_time=501.0,
                    directory=str(tmp_path),
                ),
            ]
        )
        await s.commit()

    monkeypatch.setattr("services.server_orphan_recovery.AsyncSessionLocal", session_factory)

    async def _hang_stop(timeout=None):
        raise TimeoutError("simulated timeout")

    p1 = SimpleNamespace(status="running", process=None, stop=AsyncMock(return_value=True), force_kill=AsyncMock())
    p2 = SimpleNamespace(status="running", process=None, stop=_hang_stop, force_kill=AsyncMock())
    monkeypatch.setattr(MinecraftManager, "_processes", {"srv-sd-1": p1, "srv-sd-2": p2})

    count = await stop_managed_servers_on_shutdown(timeout_per_server=1.0)
    assert count == 2
    assert p1.stop.called
    assert p2.force_kill.called

    async with session_factory() as s:
        rows = (await s.execute(select(MinecraftServer).order_by(MinecraftServer.id))).scalars().all()
        assert all(r.status == "stopped" and r.last_pid is None and r.last_pid_create_time is None for r in rows)
    await engine.dispose()


@pytest.mark.anyio
async def test_reconcile_orphaned_servers_rcon_sigterm_sigkill_and_guards(tmp_path, monkeypatch):
    """
    EN: Verify boot orphan recovery matches persisted PID/cwd safely, stops trees cleanly, and skips unrelated processes.
    JA: 起動時孤立回収が永続 PID とディレクトリ照合で安全に停止し、PID 再利用や別ディレクトリを誤爆しないことを検証する。
    """
    from services.server_orphan_recovery import reconcile_orphaned_servers_on_boot

    dir_rcon = tmp_path / "srv_rcon"
    dir_sig = tmp_path / "srv_sigterm"
    dir_cwd = tmp_path / "srv_cwd_fallback"
    dir_reused = tmp_path / "srv_pid_reused"
    dir_other = tmp_path / "unrelated_app"
    for d in (dir_rcon, dir_sig, dir_cwd, dir_reused, dir_other):
        d.mkdir(parents=True)

    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'orphan.db'}")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    session_factory = async_sessionmaker(engine, expire_on_commit=False)

    async with session_factory() as s:
        s.add_all(
            [
                MinecraftServer(
                    id="orphan-rcon",
                    name="PaperRcon",
                    display_name="Paper RCON",
                    server_type="paper",
                    port=25610,
                    rcon_enabled=True,
                    rcon_port=25620,
                    rcon_password="plain",
                    status="running",
                    last_pid=20001,
                    last_pid_create_time=1000.0,
                    directory=str(dir_rcon),
                ),
                MinecraftServer(
                    id="orphan-kill",
                    name="ForgeKill",
                    display_name="Forge Hung",
                    server_type="forge",
                    port=25611,
                    status="running",
                    last_pid=20002,
                    last_pid_create_time=2000.0,
                    directory=str(dir_sig),
                ),
                MinecraftServer(
                    id="orphan-cwd",
                    name="FallbackCwd",
                    display_name="Fallback Cwd",
                    server_type="paper",
                    port=25612,
                    status="running",
                    last_pid=None,
                    last_pid_create_time=None,
                    directory=str(dir_cwd),
                ),
                MinecraftServer(
                    id="safe-reused",
                    name="SafeReused",
                    server_type="paper",
                    port=25613,
                    status="stopped",
                    last_pid=20004,
                    last_pid_create_time=1000.0,
                    directory=str(dir_reused),
                ),
            ]
        )
        await s.commit()

    p_rcon = _FakePsutilProc(20001, name="java", cwd=str(dir_rcon), create_time=1000.0, exit_on_rcon=True)
    child_jvm = _FakePsutilProc(20999, name="java", cwd=str(dir_sig), create_time=2000.1, exit_on_terminate=False)
    p_kill = _FakePsutilProc(
        20002,
        name="bash",
        cwd=str(dir_sig),
        create_time=2000.0,
        children=[child_jvm],
        exit_on_terminate=False,
    )
    p_cwd = _FakePsutilProc(20003, name="java", cwd=str(dir_cwd), cmdline=["java", "-jar", "paper.jar"], create_time=3000.0)
    p_reused = _FakePsutilProc(20004, name="python", cwd=str(dir_other), cmdline=["python", "other.py"], create_time=9999.0)

    procs_by_pid = {
        20001: p_rcon,
        20002: p_kill,
        20003: p_cwd,
        20004: p_reused,
    }

    monkeypatch.setattr("services.server_process_probe.psutil.Process", lambda pid: procs_by_pid[pid])
    monkeypatch.setattr("services.server_orphan_recovery.psutil.Process", lambda pid: procs_by_pid[pid])
    monkeypatch.setattr(
        "services.server_orphan_recovery.psutil.process_iter",
        lambda attrs=None: list(procs_by_pid.values()),
    )

    async def _fake_rcon(host, port, password, cmd, timeout=5.0):
        if port == 25620 and cmd == "stop":
            p_rcon.alive = False
            return ("Stopping server", None)
        return ("", "err")

    monkeypatch.setattr("services.metrics_probe.rcon_execute", _fake_rcon)
    monkeypatch.setattr("services.server_lifecycle_service.wait_for_ports_released", AsyncMock(return_value=None))

    async with session_factory() as s:
        recovered = await reconcile_orphaned_servers_on_boot(grace_timeout=0.05, db=s)

    assert set(recovered) == {"orphan-rcon", "orphan-kill", "orphan-cwd"}
    assert not p_rcon.terminated and not p_rcon.killed
    assert p_kill.terminated and p_kill.killed and child_jvm.killed
    assert p_cwd.terminated and not p_cwd.alive
    # EN: Guarded unrelated/reused PID must never be touched.
    # JA: PID 再利用かつ別ディレクトリの無関係プロセスには一切触れられていないこと。
    assert p_reused.alive and not p_reused.terminated and not p_reused.killed

    async with session_factory() as s:
        safe_srv = (await s.execute(select(MinecraftServer).where(MinecraftServer.id == "safe-reused"))).scalar_one()
        assert safe_srv.last_pid is None and safe_srv.last_pid_create_time is None
        notifs = (await s.execute(select(Notification).order_by(Notification.server_id))).scalars().all()
        assert len(notifs) == 3
        assert all(n.status == "success" and n.progress == 100 and "orphan_recovered_title" in n.title for n in notifs)
        assert any(json.loads(n.detail)["pid"] == 20002 for n in notifs)
    await engine.dispose()


@pytest.mark.anyio
async def test_reconcile_orphans_handles_access_denied_safely(tmp_path, monkeypatch):
    """
    EN: Verify psutil permission errors during boot orphan scanning never crash application startup.
    JA: 起動時の孤立プロセス走査で OS 権限制限（AccessDenied）が発生しても起動失敗しないことを検証する。
    """
    from services.server_orphan_recovery import reconcile_orphaned_servers_on_boot

    srv_dir = tmp_path / "srv_denied"
    srv_dir.mkdir()
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'denied.db'}")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    session_factory = async_sessionmaker(engine, expire_on_commit=False)

    async with session_factory() as s:
        s.add(
            MinecraftServer(
                id="srv-denied",
                name="Denied",
                port=25614,
                status="running",
                last_pid=30001,
                last_pid_create_time=100.0,
                directory=str(srv_dir),
            )
        )
        await s.commit()

    def _raise_denied(*args, **kwargs):
        raise psutil.AccessDenied(30001)

    monkeypatch.setattr("services.server_orphan_recovery.psutil.Process", _raise_denied)
    monkeypatch.setattr("services.server_orphan_recovery.psutil.process_iter", _raise_denied)

    async with session_factory() as s:
        recovered = await reconcile_orphaned_servers_on_boot(db=s)
    assert recovered == []
    await engine.dispose()


def test_stop_process_tree_respects_grace_timeout(monkeypatch):
    """
    EN: Verify supervisor stop_process_tree polls until exit within grace timeout before falling back to SIGKILL.
    JA: stop_process_tree が指定された停止猶予時間内は終了を待機し、タイムアウト時のみ強制終了へ移行することを検証する。
    """
    import signal

    from scripts.startup_process_ops import stop_process_tree

    signals_sent: list[int] = []
    polls = {"count": 0}

    class _Proc:
        pid = 42424

        def poll(self):
            polls["count"] += 1
            return 0 if polls["count"] >= 3 else None

    if os.name == "nt":
        return

    monkeypatch.setattr("scripts.startup_process_ops.os.getpgid", lambda pid: pid)
    monkeypatch.setattr("scripts.startup_process_ops.os.killpg", lambda pgid, sig: signals_sent.append(sig))
    monkeypatch.setattr("scripts.startup_process_ops.time.sleep", lambda sec: None)

    stop_process_tree(_Proc(), timeout=5.0)
    assert signals_sent == [signal.SIGTERM]
