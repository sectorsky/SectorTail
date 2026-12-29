# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Restarts a group of real processes that listen on real ports. A small script takes the place of Java. It can keep its
    port for a moment after it has ended, as large servers do that had to be killed, and it can refuse to share its port
    with connections that are still being closed, as Bedrock servers do.
JA: 実際のポートで待ち受ける実際のプロセスのグループを再起動するテスト。小さなスクリプトを Java の代わりに使う。強制終了が
    必要だった大きなサーバーのように、終了後もしばらくポートを保持させることができる。Bedrock のように、閉じている途中の
    接続が残るポートでは待ち受けられないようにすることもできる。
"""

import asyncio
import json
import os
import random
import socket
import sys

import database
import pytest
import pytest_asyncio
from models import AutomationProfile, MinecraftServer, ServerGroup
from services import lifecycle_guard, minecraft_control, server_lifecycle_service
from services import server_group_runner as runner
from services.automation_engine.state_tracker import AutomationStateTracker
from services.automation_service import AutomationService
from services.minecraft import MinecraftManager
from services.server_group_service import group_members
from services.server_lifecycle_service import is_port_in_use
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker

pytestmark = pytest.mark.skipif(os.name == "nt", reason="The stand-in for Java is a script with a shebang and uses fork")

FAKE_JAVA = f"""#!{sys.executable}
import json, os, socket, sys, threading, time

port = int(open("server.properties", encoding="utf-8").read().split("server-port=")[1].split()[0])
listener = socket.socket()
if not os.path.exists("exclusive"):
    listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
listener.bind(("0.0.0.0", port))
listener.listen(50)
body = json.dumps({{"version": {{"name": "x", "protocol": 1}}, "players": {{"max": 1, "online": 0}}, "description": "x"}}).encode()
packet = b"\\0" + bytes([len(body)]) + body


def serve():
    while True:
        client, _ = listener.accept()
        try:
            client.recv(1024)
            client.sendall(bytes([len(packet)]) + packet)
            time.sleep(0.02)
        except OSError:
            pass
        client.close()


threading.Thread(target=serve, daemon=True).start()
for line in sys.stdin:
    if line.strip() == "stop":
        break
if os.path.exists("linger") and os.fork() == 0:
    os.setsid()
    for number in (0, 1, 2):
        os.close(number)
    time.sleep(1.2)
os._exit(0)
"""


def _free_port() -> int:
    """
    EN: Pick a port below the range that the system hands out for outgoing connections, so that no other test takes it.
    JA: ほかのテストに使われないよう、OS が外向きの接続に割り当てる範囲より下のポートを選ぶ。
    """
    while True:
        port = random.randint(20000, 30000)
        if not is_port_in_use(port):
            return port


@pytest_asyncio.fixture
async def folders(db_session, tmp_path, monkeypatch):
    java = tmp_path / "java"
    java.write_text(FAKE_JAVA, encoding="utf-8")
    java.chmod(0o755)

    async def resolve_java(_server):
        return str(java)

    db_session.add(ServerGroup(id="g", name="Net", ready_timeout_seconds=20))
    await db_session.flush()
    for position, name in enumerate("ab"):
        folder, port = tmp_path / name, _free_port()
        folder.mkdir()
        (folder / "server.jar").write_bytes(b"x")
        (folder / "server.properties").write_text(f"server-port={port}\n", encoding="utf-8")
        db_session.add(
            MinecraftServer(
                id=name, name=name, server_type="paper", port=port, directory=str(folder), jar_file="server.jar",
                eula_accepted=True, group_id="g", group_position=position,
            )
        )
    await db_session.commit()
    monkeypatch.setattr(database, "AsyncSessionLocal", async_sessionmaker(db_session.bind, expire_on_commit=False))
    monkeypatch.setattr(minecraft_control, "resolve_java_for_server", resolve_java)
    monkeypatch.setattr(MinecraftManager, "_processes", {})
    monkeypatch.setattr(runner, "_runs", {})
    monkeypatch.setattr(runner, "_POLL_SECONDS", 0.05)
    yield tmp_path
    for process in MinecraftManager.all().values():
        await process.force_kill()
        await asyncio.wait({process._watch_task, process._reader_task}, timeout=5)
    # EN: Let the pipes of the ended processes close before the event loop does.
    # JA: イベントループより先に、終了したプロセスのパイプを閉じさせる。
    await asyncio.sleep(0.1)


async def _begin(db_session, action: str, *, unattended: bool = True) -> runner.GroupRun:
    group = await db_session.get(ServerGroup, "g")
    members = (await group_members(db_session, ["g"]))["g"]
    return runner.begin(group, members, action, targets=members, unattended=unattended)


def _states(run: runner.GroupRun) -> list[tuple[str, str, str]]:
    return [(server.id, server.state, server.reason) for server in run.servers]


async def _operate(db_session, action: str, **options) -> list[tuple[str, str, str]]:
    run = await _begin(db_session, action, **options)
    await runner.wait_for(run)
    return _states(run)


async def _let_the_server_close_a_connection(db_session, server_id: str) -> None:
    port = await db_session.scalar(text("SELECT port FROM minecraft_servers WHERE id = :id"), {"id": server_id})
    reader, writer = await asyncio.open_connection("127.0.0.1", port)
    writer.write(b"x")
    await asyncio.wait_for(reader.read(), timeout=5)
    writer.close()
    await writer.wait_closed()


DONE = [("a", "done", ""), ("b", "done", "")]


@pytest.mark.asyncio
@pytest.mark.parametrize("slow", ["", "a", "b", "ab"])
async def test_a_restart_waits_until_the_ports_are_free_again(db_session, folders, slow):
    for name in slow:
        (folders / name / "linger").touch()
    assert await _operate(db_session, "start") == DONE
    assert await _operate(db_session, "restart") == DONE


@pytest.mark.asyncio
@pytest.mark.skipif(sys.platform != "linux", reason="Relies on how long Linux keeps closed connections")
async def test_a_scheduled_restart_outlasts_the_closed_connections_of_a_server(db_session, folders):
    """
    EN: The second server closes the connections itself, so Linux keeps its port for 60 seconds after it has stopped.
    JA: 2 台目は自分から接続を閉じるため、停止した後も Linux が 60 秒間ポートを解放しない。
    """
    (folders / "b" / "exclusive").touch()
    assert await _operate(db_session, "start") == DONE
    await _let_the_server_close_a_connection(db_session, "b")
    db_session.add(
        AutomationProfile(
            id="rule", name="Daily", group_id="g", trigger_type="schedule",
            tasks=json.dumps([{"task_type": "group_restart", "params": {}}]), notification_center_mode="all",
        )
    )
    await db_session.commit()
    outcome = await AutomationService(AutomationStateTracker()).execute("rule")
    assert (outcome["status"], _states(runner.latest_run("g"))) == ("success", DONE)


@pytest.fixture
def closing(monkeypatch):
    """
    EN: Present every taken port as one that only holds closing connections, and allow no time for ports in real use.
    JA: ふさがっているポートをすべて「閉じている途中の接続だけが残っている」とみなし、使用中のポートは待たないようにする。
    """
    monkeypatch.setattr(server_lifecycle_service, "has_only_closing_connections", lambda _port: True)
    monkeypatch.setattr(server_lifecycle_service, "_CLOSING_POLL_SECONDS", 0.05)
    monkeypatch.setattr(runner, "_PORT_WAIT_SECONDS", 0.0)
    monkeypatch.setattr(minecraft_control, "_UNATTENDED_PORT_WAIT_SECONDS", 0.0)


@pytest.mark.asyncio
@pytest.mark.parametrize("unattended", [True, False])
@pytest.mark.parametrize("steps", [("restart",), ("stop", "start")])
async def test_every_way_to_start_a_group_waits_for_closing_connections(db_session, folders, closing, steps, unattended):
    for name in "ab":
        (folders / name / "linger").touch()
    assert await _operate(db_session, "start") == DONE
    for step in steps:
        assert await _operate(db_session, step, unattended=unattended) == DONE


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "end, status, state",
    [
        (lambda run: runner.cancel_run(run), "cancelled", ("b", "not_run", "")),
        (lambda _run: lifecycle_guard.cancel("b"), "failed", ("b", "failed", "force_stopped")),
    ],
)
async def test_the_wait_for_a_port_can_be_ended(db_session, folders, closing, end, status, state):
    port = await db_session.scalar(text("SELECT port FROM minecraft_servers WHERE id = 'b'"))
    with socket.socket() as other:
        other.bind(("0.0.0.0", port))
        other.listen(1)
        run = await _begin(db_session, "start")
        async with asyncio.timeout(20):
            while run.servers[1].state != "starting":
                await asyncio.sleep(0.02)
        await asyncio.sleep(0.2)
        assert run.status == "running"
        end(run)
        await asyncio.wait_for(runner.wait_for(run), timeout=10)
    assert (run.status, _states(run)) == (status, [DONE[0], state])


@pytest.mark.asyncio
async def test_a_port_taken_by_something_else_is_still_reported(db_session, folders, monkeypatch):
    monkeypatch.setattr(minecraft_control, "_UNATTENDED_PORT_WAIT_SECONDS", 0.2)
    port = await db_session.scalar(text("SELECT port FROM minecraft_servers WHERE id = 'a'"))
    with socket.socket() as other:
        other.bind(("0.0.0.0", port))
        other.listen(1)
        assert await _operate(db_session, "start") == [("a", "failed", "port_in_use"), ("b", "not_run", "")]


@pytest.mark.asyncio
async def test_a_status_that_cannot_be_stored_does_not_fail_the_restart(db_session, folders, monkeypatch):
    assert await _operate(db_session, "start") == DONE
    original = database.AsyncSessionLocal.class_.commit
    refused = []

    async def refuse_once_per_change(self):
        if any(isinstance(row, MinecraftServer) for row in self.dirty) and len(refused) % 2 == 0:
            refused.append(True)
            await self.rollback()
            raise RuntimeError("database is locked")
        if any(isinstance(row, MinecraftServer) for row in self.dirty):
            refused.append(False)
        await original(self)

    with monkeypatch.context() as patch:
        patch.setattr(database.AsyncSessionLocal.class_, "commit", refuse_once_per_change)
        assert await _operate(db_session, "restart") == DONE
    assert refused
    statuses = (await db_session.execute(text("SELECT status FROM minecraft_servers"))).scalars().all()
    assert statuses == ["running", "running"]
